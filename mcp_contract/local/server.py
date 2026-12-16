"""Independent local stdio MCP server. No Aimino gateway or HTTP listener."""
import argparse
import asyncio
from pathlib import Path

from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server
from mcp_contract.adapter import ident
from mcp_contract.gateway import GatewayDomain
from mcp_contract.local.client import local_adapter
from mcp_contract.local.portable import default_runtime
from mcp_contract.local import suite, snapshot, providers

def create_server(path: Path, actor: str, portable=False, exported=None):
    if not path.is_absolute() or not ident(actor):
        raise ValueError("absolute socket path and local identity required")
    server = Server("sb11-local")
    # The OS-launched stdio process and same-UID native socket are the trust
    # boundary. Actor is fixed at launch, never supplied by a tool caller.
    adapter=local_adapter(path,actor,portable)
    domain = GatewayDomain(adapter, lambda: actor)
    @server.list_tools()
    async def list_tools():
        tools=domain.extend_catalog([])
        for t in tools:
            if t.name=="get_status":
                t.inputSchema={"type":"object","properties":{"conversation_id":{"type":"string","minLength":1,"maxLength":220}},"additionalProperties":False}
                t.description="Read local queue and response-capture capability. provider_connected reports an authenticated API provider; response_capture_available reports the separate rendered-DOM answer channel. can_read_responses is true when either is available."
            if t.name=="get_result":t.description="Read exact job status and, when captured, its correlated assistant answer. Inspect source and verified_provider_response before treating it as provider-authenticated."
        return providers.schemas(tools+suite.catalog())+(snapshot.tools() if exported is not None else [])
    @server.call_tool(validate_input=True)
    async def call_tool(name, arguments):
        if exported is not None and name in snapshot.NAMES:
            return await snapshot.execute(adapter,actor,exported,name,arguments or {})
        async def invoke(tool,args):
            if tool in (*suite.EXTRA,"get_status"):
                return await suite.execute(adapter,actor,tool,args)
            return await domain.dispatch(tool,args)
        return await providers.execute(adapter,actor,name,arguments or {},invoke)
    return server

async def run(path, actor, portable=False, exported=None):
    server=create_server(path,actor,portable,exported)
    async with stdio_server() as (read,write):
        await server.run(read,write,server.create_initialization_options())

def main():
    p=argparse.ArgumentParser(description=__doc__)
    group=p.add_mutually_exclusive_group()
    group.add_argument("--socket",type=Path,help="legacy Linux socket")
    group.add_argument("--runtime",type=Path)
    p.add_argument("--actor",default="local-owner")
    p.add_argument("--conversation-export",type=Path,help="Explicit user-selected official export ZIP or JSON")
    p.add_argument("--export-conversation",help="Exact saved conversation ID")
    a=p.parse_args()
    if bool(a.conversation_export)!=bool(a.export_conversation):
        p.error("Both --conversation-export and --export-conversation are required")
    exported=None
    if a.conversation_export:
        try:exported=snapshot.load(a.conversation_export,a.export_conversation)
        except Exception:p.error("Could not load the selected conversation export")
    asyncio.run(run(a.socket or a.runtime or default_runtime(),a.actor,a.socket is None,exported))

if __name__=="__main__":
    main()
