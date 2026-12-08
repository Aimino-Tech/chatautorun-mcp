#!/usr/bin/env python3
"""Queue-only Chrome native messaging relay. Linux, same-user, no network."""
import argparse, fcntl, json, os, re, select, socket, stat, struct, sys
from pathlib import Path

try:
    from mcp_contract.local.protocol import LIMIT,ID,checked_request
except ModuleNotFoundError:
    from protocol import LIMIT,ID,checked_request

def frame_out(value):
    b=json.dumps(value,separators=(",",":"),ensure_ascii=True).encode()
    if len(b)>LIMIT:raise ValueError("oversize")
    sys.stdout.buffer.write(struct.pack("=I",len(b))+b);sys.stdout.buffer.flush()

def exact(n):
    out=b""
    while len(out)<n:
        part=os.read(0,n-len(out))
        if not part:raise EOFError()
        out+=part
    return out

def frame_in():
    n=struct.unpack("=I",exact(4))[0]
    if not 0<n<=LIMIT:raise ValueError("oversize")
    return json.loads(exact(n))

def same_user(c):
    return struct.unpack("3i",c.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))[1]==os.getuid()

def serve(path,actor):
    if not ID.fullmatch(actor):raise ValueError("actor")
    parent=path.parent
    info=parent.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.getuid() or stat.S_IMODE(info.st_mode)!=0o700:
        raise ValueError("private directory required")
    lock=os.open(parent/"host.lock",os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as server:
            if path.exists() or path.is_symlink():raise ValueError("socket already exists")
            server.bind(str(path));os.chmod(path,0o600);server.listen(4)
            try:
                frame_out({"type":"hello","actor":actor})
                if not select.select([0],[],[],6)[0]:raise ValueError("handshake-timeout")
                first=frame_in()
                if first!={"type":"ready"}:raise ValueError("handshake-rejected")
                while True:
                    ready,_,_=select.select([0,server],[],[])
                    if 0 in ready:break
                    with server.accept()[0] as c:
                        c.settimeout(6)
                        try:
                            if not same_user(c):raise ValueError("denied")
                            raw=c.makefile("rb").readline(LIMIT+1)
                            if not raw.endswith(b"\n") or len(raw)>LIMIT:raise ValueError("oversize")
                            command=checked_request(raw,actor)
                        except (ValueError,OSError,TypeError,KeyError):
                            try:c.sendall(b'{"ok":false,"error":"INVALID_REQUEST"}\n')
                            except OSError:pass
                            continue
                        request_id=os.urandom(16).hex()
                        frame_out({"id":request_id,"actor":actor,"command":command})
                        if not select.select([0],[],[],6)[0]:break
                        result=frame_in()
                        if not isinstance(result,dict) or result.get("id")!=request_id or not isinstance(result.get("result"),dict):break
                        data=json.dumps(result["result"],separators=(",",":"),ensure_ascii=True).encode()
                        if len(data)>LIMIT:break
                        try:c.sendall(data+b"\n")
                        except OSError:pass
            finally:path.unlink(missing_ok=True)
    finally:os.close(lock)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--socket",type=Path,required=True)
    parser.add_argument("--actor",required=True)
    parser.add_argument("--origin",required=True)
    parser.add_argument("chrome_origin")
    parser.add_argument("parent_window",nargs="?")
    args=parser.parse_args()
    if args.chrome_origin!=args.origin or not re.fullmatch(r"chrome-extension://[a-p]{32}/",args.origin):sys.exit(2)
    try:serve(args.socket,args.actor)
    except (ValueError,OSError,EOFError) as exc:
        print("SB11 native host terminated:",type(exc).__name__,file=sys.stderr)
        sys.exit(2)
