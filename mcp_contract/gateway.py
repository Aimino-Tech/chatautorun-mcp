"""Mount four domain tools in the existing gateway's low-level MCP hooks.

No new server or transport. The gateway supplies its verified operator
subject and actual ports, and retains ownership of PersistentMCPBroker.
"""
import json
from collections.abc import Callable, Sequence
from mcp.types import CallToolResult, CallToolRequest, ServerResult, TextContent, Tool, ToolAnnotations
from mcp_contract.adapter import Adapter, TOOLS, ident, failure, MAX_PROMPT_CHARS

def _id():
    return {"type": "string", "minLength": 1, "maxLength": 220,
            "pattern": "^[a-zA-Z0-9_.:@|+~-]+$"}

def _schema(fields):
    return {"type": "object", "properties": fields,
            "required": list(fields), "additionalProperties": False}

def _specs():
    descriptions = ("Read selected authorized session and queue status.",
                    "Delegate a prompt to the exact conversation's existing queue.",
                    "Return only the exact job's correlated final answer.",
                    "Cancel only an unclaimed existing queue item.")
    schemas = (_schema({}), _schema({"conversation_id": _id(), "prompt": {
        "type": "string", "minLength": 1, "maxLength": MAX_PROMPT_CHARS},
        "request_id": _id()}), _schema({"job_id": _id()}), _schema({"job_id": _id()}))
    return [Tool(name=name, description=desc, inputSchema=schema,
                 annotations=ToolAnnotations(readOnlyHint=name=="get_status",
                    destructiveHint=name=="cancel_job", idempotentHint=True,
                    openWorldHint=name=="submit_prompt"))
            for name, desc, schema in zip(TOOLS, descriptions, schemas)]

def _response(value):
    return CallToolResult(content=[TextContent(type="text", text=json.dumps(value, ensure_ascii=True))],
                          structuredContent=value, isError=value.get("ok") is not True)

class GatewayDomain:
    """Use extend_catalog in list_tools and dispatch in existing call_tool."""
    __slots__ = ("adapter", "authorize")

    def __init__(self, adapter: Adapter, authorize: Callable[[], str]):
        if not callable(authorize):
            raise TypeError("verified operator callback required")
        self.adapter, self.authorize = adapter, authorize

    def extend_catalog(self, existing: Sequence[Tool]) -> list[Tool]:
        if set(TOOLS).intersection(t.name for t in existing):
            raise ValueError("SB11 domain tool name collision")
        return [*existing, *_specs()]

    async def dispatch(self, name, arguments):
        if not isinstance(name, str) or name not in TOOLS:
            return _response(failure("INVALID_REQUEST"))
        try:
            actor = self.authorize()
            if not ident(actor):
                return _response(failure("OPERATOR_DENIED"))
        except Exception:
            return _response(failure("OPERATOR_DENIED"))
        return _response(await self.adapter.call(actor, name, arguments))


def mount_existing_gateway(mcp, adapter: Adapter, *, require_operator, verified_subject):
    """Register in the already-created gateway, preserving its existing transport.

    Call once after the gateway has installed its upstream list/call handlers,
    before serving requests. The real adapter is injected by the gateway owner;
    this function never constructs a browser, queue, provider, or auth system.
    """
    if not isinstance(adapter, Adapter):
        raise TypeError("configured SB11 adapter required")
    if not callable(require_operator) or not callable(verified_subject):
        raise TypeError("existing verified operator and subject callbacks required")
    if getattr(mcp, "_sb11_domain_mounted", False):
        raise ValueError("SB11 domain already mounted")
    server = mcp._mcp_server
    original_list = mcp.list_tools
    original_call = server.request_handlers[CallToolRequest]

    def authorize():
        require_operator()
        return verified_subject()

    domain = GatewayDomain(adapter, authorize)

    async def list_with_domain():
        return domain.extend_catalog(await original_list())

    async def dispatch(request):
        if request.params.name not in TOOLS:
            return await original_call(request)
        # Do not even discover upstreams for an unauthorized domain caller.
        try:
            if not ident(authorize()):
                raise PermissionError()
        except Exception:
            return ServerResult(_response(failure("OPERATOR_DENIED")))
        # A later upstream discovery must not silently shadow another tool.
        try:
            domain.extend_catalog(await original_list())
        except Exception:
            return ServerResult(_response(failure("DOMAIN_CATALOG_UNAVAILABLE")))
        return ServerResult(await domain.dispatch(request.params.name,
                                                  request.params.arguments or {}))

    mcp.list_tools = list_with_domain
    server.list_tools()(list_with_domain)
    server.request_handlers[CallToolRequest] = dispatch
    mcp._sb11_domain_mounted = True
    return domain
