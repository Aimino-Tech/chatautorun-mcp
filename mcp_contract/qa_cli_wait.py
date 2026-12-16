"""Actual CLI -> stdio MCP server -> native process, synthetic queued peer."""
import json, queue, subprocess, sys, time
from dataclasses import asdict
from mcp_contract.adapter import Binding,Job,digest_for
from mcp_contract.test_native_recovery import NativeRecoveryTests
from mcp_contract.test_portable import write_frame

def main():
    f=NativeRecoveryTests(methodName='test_kill_during_rpc_then_restart_replaces_stale_endpoint')
    f.setUp()
    try:
        f.process,frames=f.start()
        f.ready(frames)
        b=Binding("session-1","tab-1","chat-a","doc-1")
        j=asdict(Job("job-1",b,digest_for("chat-a","QA synthetic prompt"),"queued",actor="owner",request_id="wait-regression",revision=1))
        start=time.monotonic()
        p=subprocess.Popen([sys.executable,"-m","mcp_contract.local.check","--runtime",str(f.runtime),"--actor","owner","send-wait","--conversation","chat-a","--request-id","wait-regression","--prompt","QA synthetic prompt","--seconds","31"],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        ops=[]
        try:
            until=start+45
            while p.poll() is None and time.monotonic()<until:
                try:cmd=frames.get(timeout=.15)
                except queue.Empty:continue
                op=cmd["command"]["op"]
                ops.append(op)
                assert op in ("lookup","get"),op
                if op=="lookup":assert cmd["command"]["request_id"]=="wait-regression"
                else:assert cmd["command"]["job_id"]=="job-1"
                write_frame(f.process.stdin,{"id":cmd["id"],"result":{"ok":True,"job":j}})
            out,err=p.communicate(timeout=3)
            elapsed=time.monotonic()-start
            assert p.returncode==0,(p.returncode,out,err)
            data=json.loads(out)
            assert data=={"ok":True,"conversation_id":"chat-a","request_id":"wait-regression","job_id":"job-1","status":"queued","answer_available":False,"response_status":"pending","timed_out":True,"provider":"chatgpt"},data
            assert elapsed>=31 and ops.count("lookup")==1 and ops.count("get")>=20,(elapsed,ops)
            print("PASS actual 31-second CLI wait",round(elapsed,2),"seconds",len(ops),"native RPCs, no enqueue/retry/cancel",flush=True)
            print("MCP_CLI_LONG_WAIT_ALL_PASS",flush=True)
        finally:
            if p.poll() is None:p.kill();p.wait(timeout=5)
    finally:f.doCleanups()

if __name__=="__main__":main()
