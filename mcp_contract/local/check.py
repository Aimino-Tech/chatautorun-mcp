"""Direct MCP client for manual acceptance; status is read-only by default."""
import argparse
import asyncio
import json
import sys
from pathlib import Path
from datetime import timedelta
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from .portable import default_runtime
from .suite import TOOLS_LOCAL

WAIT_LIMITS = {"wait_for_job": 20, "send_and_wait": 120,
               "send_and_get_response": 120, "wait_for_completion": 120,
               "send_and_wait_for_completion": 120}

def tool_read_timeout(tool, arguments):
    # Keep initialize/list_tools bounded to 30s. The individual tool call
    # must allow the server's advertised wait plus serialization overhead.
    maximum = WAIT_LIMITS.get(tool)
    seconds = arguments.get("timeout_seconds")
    if maximum is not None and type(seconds) is int and 1 <= seconds <= maximum:
        return timedelta(seconds=max(30, seconds + 10))
    return timedelta(seconds=30)

async def call(socket_path, actor, tool, arguments, portable=False):
    params=StdioServerParameters(command=sys.executable,
        args=["-m","mcp_contract.local.server","--runtime" if portable else "--socket",str(socket_path),"--actor",actor])
    async with stdio_client(params) as (read,write), ClientSession(
        read,write,read_timeout_seconds=timedelta(seconds=30)) as client:
        await client.initialize()
        catalog={t.name for t in (await client.list_tools()).tools}
        if catalog!=TOOLS_LOCAL:
            raise RuntimeError("unexpected tool catalog")
        response=await client.call_tool(tool,arguments,read_timeout_seconds=tool_read_timeout(tool,arguments))
        if not isinstance(response.structuredContent,dict):
            raise RuntimeError("invalid MCP response")
        return response.structuredContent

def main():
    p=argparse.ArgumentParser(description=__doc__)
    group=p.add_mutually_exclusive_group()
    group.add_argument("--socket",type=Path)
    group.add_argument("--runtime",type=Path)
    p.add_argument("--actor",default="local-owner")
    p.add_argument("--provider",choices=["chatgpt","muse","dots","gemini","all"])
    sub=p.add_subparsers(dest="operation")
    sub.add_parser("status").add_argument("--conversation")
    sub.add_parser("diagnose")
    sub.add_parser("chats")
    repeat=sub.add_parser("repeat");repeat.add_argument("--job-id",required=True);repeat.add_argument("--count",required=True,type=int)
    update=sub.add_parser("edit");update.add_argument("--job-id",required=True);update.add_argument("--prompt");update.add_argument("--count",type=int)
    for op in ("pause","resume","queue"):
        sub.add_parser(op).add_argument("--conversation",required=True)
    jobs=sub.add_parser("jobs");jobs.add_argument("--limit",type=int,default=20);jobs.add_argument("--conversation")
    wait=sub.add_parser("wait");wait.add_argument("--job-id",required=True);wait.add_argument("--seconds",type=int,default=15)
    for operation in ("submit","send-wait"):
        send=sub.add_parser(operation)
        send.add_argument("--conversation",required=True)
        send.add_argument("--request-id",required=True)
        send.add_argument("--prompt",required=True)
        if operation=="send-wait":send.add_argument("--seconds",type=int,default=15)
    for operation in ("result","cancel"):
        cmd=sub.add_parser(operation);cmd.add_argument("--job-id",required=True)
    a=p.parse_args()
    operation=a.operation or "status"
    if operation=="diagnose":
        from .diagnose import diagnose
        print(json.dumps(diagnose(a.runtime or default_runtime(),a.actor),indent=2))
        return 0
    tools={"edit":"update_job","pause":"pause_queue","resume":"resume_queue","queue":"inspect_queue","repeat":"set_repeat","chats":"list_chats","status":"get_status","submit":"submit_prompt","send-wait":"send_and_wait","result":"get_result","cancel":"cancel_job","jobs":"list_jobs","wait":"wait_for_job"}
    args={}
    if operation in ("submit","send-wait"):
        args={"conversation_id":a.conversation,"request_id":a.request_id,"prompt":a.prompt}
        if operation=="send-wait":args["timeout_seconds"]=a.seconds
    elif operation in ("pause","resume","queue"):args={"conversation_id":a.conversation}
    elif operation=="edit":args={"job_id":a.job_id,**({"prompt":a.prompt} if a.prompt is not None else {}),**({"repeat_count":a.count} if a.count is not None else {})}
    elif operation=="repeat":args={"job_id":a.job_id,"repeat_count":a.count}
    elif operation=="status" and getattr(a,"conversation",None):args={"conversation_id":a.conversation}
    elif operation=="jobs":args={"limit":a.limit,**({"conversation_id":a.conversation} if a.conversation else {})}
    elif operation=="wait":args={"job_id":a.job_id,"timeout_seconds":a.seconds}
    elif operation in ("result","cancel"):args={"job_id":a.job_id}
    if operation in ("wait","send-wait") and not 1 <= a.seconds <= WAIT_LIMITS[tools[operation]]:
        p.error(f"--seconds must be between 1 and {WAIT_LIMITS[tools[operation]]}")
    if a.provider:args["provider"]=a.provider
    r=asyncio.run(call(a.socket or a.runtime or default_runtime(),a.actor,tools[operation],args,a.socket is None))
    print(json.dumps(r,ensure_ascii=False,indent=2))
    return 0 if r.get("ok") is True and (operation!="status" or r.get("gateway_connected") is True) else 1

if __name__=="__main__":sys.exit(main())
