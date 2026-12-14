"""Chrome native host: binary stdio and authenticated loopback."""
import argparse,json,os,queue,socket,struct,sys,threading
from pathlib import Path
from .portable import LIMIT,config,default_runtime,host_lock,write_private,remove_endpoint,server_request,server_response
from .protocol import checked_request, _unique_object
from .identity import configured_origins

def native_exact(n):
    result=bytearray()
    while len(result)<n:
        part=os.read(0,n-len(result))
        if not part:raise EOFError()
        result.extend(part)
    return bytes(result)

def native_read():
    n=struct.unpack("=I",native_exact(4))[0]
    if not 0<n<=LIMIT:raise ValueError("oversize native frame")
    return json.loads(native_exact(n),object_pairs_hook=_unique_object)

def native_write(value):
    body=json.dumps(value,ensure_ascii=True,separators=(",",":")).encode()
    if len(body)>LIMIT:raise ValueError("oversize native frame")
    sys.stdout.buffer.write(struct.pack("=I",len(body))+body)
    sys.stdout.buffer.flush()

def serve(runtime,origin):
    c,key=config(runtime)
    if origin not in configured_origins(c):raise PermissionError("extension origin mismatch")
    actor=c["actor"];inbox=queue.Queue(maxsize=2);closed=threading.Event()
    events={};event_lock=threading.Lock()
    def reader():
        try:
            while True:
                msg=native_read()
                if isinstance(msg,dict) and msg.get("type")=="response.shared":
                    v=msg.get("value")
                    if (not isinstance(v,dict) or set(v)!={"event","event_id","job_id","request_id","conversation_id","answer","source","verified_provider_response"}
                        or v.get("event")!="response.shared" or v.get("source")!="user_shared" or v.get("verified_provider_response") is not False
                        or any(not isinstance(v.get(k),str) or not 0<len(v[k])<=220 for k in ("event_id","job_id","request_id","conversation_id"))
                        or not isinstance(v.get("answer"),str) or not v["answer"].strip() or len(v["answer"])>10000
                        or len(json.dumps(v,ensure_ascii=True).encode())>70000):raise ValueError("invalid shared event")
                    with event_lock:
                        prior=events.get(v["job_id"])
                        if prior is not None and prior!=v or prior is None and len(events)>=20:raise ValueError("shared event conflict")
                        events[v["job_id"]]=v
                    continue
                inbox.put(msg,timeout=1)
        except (EOFError,ValueError,OSError,queue.Full):
            closed.set()
            # Wake an outstanding RPC immediately on malformed input or EOF.
            try:inbox.put_nowait(None)
            except queue.Full:pass
    threading.Thread(target=reader,daemon=True).start()
    with host_lock(runtime),socket.socket(socket.AF_INET,socket.SOCK_STREAM) as listener:
        # Re-read after acquiring the exclusive lock to prevent stale config
        # during an installer/host start race; no session may inherit a grant.
        current,current_key=config(runtime)
        if current!=c or current_key!=key or origin not in configured_origins(current):
            raise PermissionError("extension binding changed during startup")
        if sys.platform=="win32":listener.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        listener.bind(("127.0.0.1",0));listener.listen(4);listener.settimeout(.25)
        endpoint=runtime/"endpoint.json"
        # Invalidate a crashed host endpoint before advertising a new session.
        # The exclusive lock prevents another live host from owning this path.
        remove_endpoint(endpoint)
        try:
            native_write({"type":"hello","actor":actor,"features":["user_shared_response"]})
            if inbox.get(timeout=6)!={"type":"ready"}:raise ValueError("handshake")
            write_private(endpoint,json.dumps({"port":listener.getsockname()[1]}).encode())
            while not closed.is_set():
                try:conn,_=listener.accept()
                except TimeoutError:continue
                with conn:
                    conn.settimeout(2)
                    try:raw,nonce=server_request(conn,key)
                    except (PermissionError,ValueError,EOFError,OSError):continue
                    try:command=checked_request(raw,actor)
                    except (ValueError,TypeError,KeyError):
                        try:server_response(conn,key,nonce,b'{"ok":false,"error":"INVALID_REQUEST"}')
                        except OSError:pass
                        continue
                    if closed.is_set():break
                    rid=os.urandom(16).hex()
                    native_write({"id":rid,"actor":actor,"command":command})
                    result=inbox.get(timeout=6)
                    if not isinstance(result,dict) or result.get("id")!=rid or not isinstance(result.get("result"),dict):
                        raise ValueError("native correlation")
                    value=result["result"]
                    if command["op"]=="shared_result" and value.get("ok") and value.get("status")=="shared":
                        with event_lock:event=events.get(command["job_id"])
                        if (event is not None and all(event[k]==value.get(k) for k in ("event_id","job_id","request_id","conversation_id"))
                            and event["conversation_id"]==command.get("expected_binding",{}).get("conversation_id")):
                            value={**event,"ok":True,"status":"user_shared_response"}
                        else:value={"ok":False,"error":"SHARED_EVENT_UNCONFIRMED"}
                    data=json.dumps(value,ensure_ascii=True,separators=(",",":")).encode()
                    try:server_response(conn,key,nonce,data)
                    except OSError:pass
        finally:remove_endpoint(endpoint)

def main():
    if sys.platform=="win32":
        import msvcrt
        msvcrt.setmode(sys.stdin.fileno(),os.O_BINARY)
        msvcrt.setmode(sys.stdout.fileno(),os.O_BINARY)
    p=argparse.ArgumentParser()
    p.add_argument("--runtime",type=Path,default=default_runtime())
    p.add_argument("origin")
    p.add_argument("--parent-window",default=None)
    a=p.parse_args()
    try:serve(a.runtime,a.origin)
    except (ValueError,OSError,EOFError,queue.Empty) as e:
        print("SB11 host stopped:",type(e).__name__, "errno=",getattr(e,"errno",None), "winerror=",getattr(e,"winerror",None),file=sys.stderr)
        return 1
    return 0

if __name__=="__main__":sys.exit(main())
