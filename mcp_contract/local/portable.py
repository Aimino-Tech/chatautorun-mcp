"""Authenticated loopback, Windows and Linux. No remote service."""
import hmac,json,os,secrets,socket,stat,struct,sys,time
from contextlib import contextmanager
from pathlib import Path
from .identity import configured_origins
from .protocol import _unique_object

LIMIT=1024*1024
def default_runtime():
    if sys.platform=="win32":
        return Path(os.environ["LOCALAPPDATA"])/"SB11-MCP"
    return Path.home()/".local/share/sb11-mcp-portable"

def _win_private(path,create=False):
    import win32api,win32security as w,win32con,ntsecuritycon as n
    token=w.OpenProcessToken(win32api.GetCurrentProcess(),win32con.TOKEN_QUERY)
    try:sid=w.GetTokenInformation(token,w.TokenUser)[0]
    finally:token.Close()
    if create:
        acl=w.ACL()
        acl.AddAccessAllowedAceEx(w.ACL_REVISION,3 if path.is_dir() else 0,n.FILE_ALL_ACCESS,sid)
        w.SetNamedSecurityInfo(str(path),w.SE_FILE_OBJECT,
            w.OWNER_SECURITY_INFORMATION|w.DACL_SECURITY_INFORMATION|w.PROTECTED_DACL_SECURITY_INFORMATION,sid,None,acl,None)
    sd=w.GetNamedSecurityInfo(str(path),w.SE_FILE_OBJECT,w.OWNER_SECURITY_INFORMATION|w.DACL_SECURITY_INFORMATION)
    acl=sd.GetSecurityDescriptorDacl()
    if sd.GetSecurityDescriptorOwner()!=sid or acl is None or acl.GetAceCount()!=1:
        raise PermissionError("runtime ACL not private")
    ace=acl.GetAce(0)
    if ace[0][0]!=0 or ace[2]!=sid:raise PermissionError("runtime ACL not private")

def check_private(path,directory=False):
    st=path.lstat()
    if stat.S_ISLNK(st.st_mode) or getattr(st,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0):
        raise PermissionError("links not permitted")
    if not (stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode)):
        raise PermissionError("invalid file type")
    if sys.platform=="win32":_win_private(path)
    elif st.st_uid!=os.getuid() or stat.S_IMODE(st.st_mode)!=(0o700 if directory else 0o600):
        raise PermissionError("runtime permissions not private")

def init_runtime(path):
    if not path.is_absolute():raise ValueError("absolute runtime required")
    if not path.exists():
        path.mkdir(parents=True,mode=0o700)
        if sys.platform=="win32":_win_private(path,True)
    check_private(path,True)

def _retry_windows_file_operation(operation):
    # Windows readers may briefly hold handles without FILE_SHARE_DELETE.
    # Retry only bounded file-sharing errors, never bypass ACL validation.
    deadline=time.monotonic()+2
    while True:
        try:return operation()
        except OSError as error:
            if sys.platform!="win32" or getattr(error,"winerror",None) not in (5,32,33) or time.monotonic()>=deadline:
                raise
            time.sleep(.025)


def remove_endpoint(path):
    # Called only by the native host while holding the runtime lock.
    try:check_private(path)
    except FileNotFoundError:return
    _retry_windows_file_operation(lambda:path.unlink(missing_ok=True))


def write_private(path,data):
    tmp=path.with_name(path.name+"."+secrets.token_hex(8)+".tmp")
    try:
        fd=os.open(tmp,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        with os.fdopen(fd,"wb") as f:
            if sys.platform=="win32":_win_private(tmp,True)
            f.write(data)
        check_private(tmp)
        _retry_windows_file_operation(lambda:os.replace(tmp,path))
    finally:tmp.unlink(missing_ok=True)

def read_private(path,maxlen=4096):
    check_private(path)
    with path.open("rb") as f:data=f.read(maxlen+1)
    if len(data)>maxlen:raise ValueError("oversize config")
    return data

def config(runtime):
    check_private(runtime,True)
    c=json.loads(read_private(runtime/"config.json"),object_pairs_hook=_unique_object)
    if not isinstance(c,dict) or set(c) not in ({"actor","origin","key"},{"actor","origin","key","allowed_origins"}):raise ValueError("invalid config")
    configured_origins(c)
    key=bytes.fromhex(c["key"])
    if len(key)!=32:raise ValueError("invalid key")
    return c,key

@contextmanager
def host_lock(runtime):
    p=runtime/"host.lock"
    try:
        fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_RDWR,0o600)
        if sys.platform=="win32":_win_private(p,True)
        os.write(fd,b"0")
    except FileExistsError:
        check_private(p)
        fd=os.open(p,os.O_RDWR)
    try:
        check_private(p)
        os.lseek(fd,0,os.SEEK_SET)
        if sys.platform=="win32":
            import msvcrt
            msvcrt.locking(fd,msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield
    finally:os.close(fd)

def mac(key,label,nonce,body=b""):
    return hmac.digest(key,label+b"\0"+nonce+body,"sha256")

def exact(sock,n):
    result=bytearray()
    deadline=time.monotonic()+(sock.gettimeout() or 2)
    while len(result)<n:
        remaining=deadline-time.monotonic()
        if remaining<=0:raise TimeoutError("frame deadline")
        sock.settimeout(remaining)
        piece=sock.recv(n-len(result))
        if not piece:raise EOFError("connection closed")
        result.extend(piece)
    return bytes(result)

def send_frame(sock,body):
    if len(body)>LIMIT:raise ValueError("oversize")
    sock.sendall(struct.pack("!I",len(body))+body)

def recv_frame(sock):
    n=struct.unpack("!I",exact(sock,4))[0]
    if not 0<n<=LIMIT:raise ValueError("invalid frame")
    return exact(sock,n)

def server_request(sock,key):
    client=exact(sock,32);host=secrets.token_bytes(32);nonce=client+host
    sock.sendall(host+mac(key,b"host",nonce))
    packet=recv_frame(sock)
    if len(packet)<33 or not hmac.compare_digest(packet[:32],mac(key,b"request",nonce,packet[32:])):
        raise PermissionError("local authentication failed")
    return packet[32:],nonce

def server_response(sock,key,nonce,body):
    send_frame(sock,mac(key,b"response",nonce,body)+body)

def exchange(runtime,actor,command):
    c,key=config(runtime)
    if c["actor"]!=actor:raise PermissionError("actor mismatch")
    endpoint=json.loads(read_private(runtime/"endpoint.json"),object_pairs_hook=_unique_object)
    if not isinstance(endpoint,dict):raise ValueError("invalid endpoint")
    port=endpoint.get("port")
    if type(port) is not int or not 1<=port<=65535:raise ValueError("invalid endpoint")
    raw=json.dumps({"actor":actor,"command":command},ensure_ascii=True,separators=(",",":")).encode()
    with socket.create_connection(("127.0.0.1",port),timeout=2) as sock:
        sock.settimeout(2)
        client=secrets.token_bytes(32);sock.sendall(client)
        proof=exact(sock,64);nonce=client+proof[:32]
        if not hmac.compare_digest(proof[32:],mac(key,b"host",nonce)):
            raise PermissionError("unverified host")
        send_frame(sock,mac(key,b"request",nonce,raw)+raw)
        sock.settimeout(7)
        reply=recv_frame(sock)
        if len(reply)<33 or not hmac.compare_digest(reply[:32],mac(key,b"response",nonce,reply[32:])):
            raise PermissionError("unverified response")
        value=json.loads(reply[32:],object_pairs_hook=_unique_object)
        if not isinstance(value,dict):raise ValueError("invalid response")
        return value
