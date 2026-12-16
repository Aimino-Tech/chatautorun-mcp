"""Provider-aware tool boundary. Native queue remains authoritative."""
from . import suite
from mcp_contract.gateway import _response
PROVIDERS=("chatgpt","muse","dots","gemini")
SCOPED={"get_status","list_chats","list_jobs","submit_prompt","submit_batch","inspect_queue","pause_queue","resume_queue","send_and_wait","send_and_get_response","send_and_wait_for_completion"}
JOB_TOOLS={"get_result","cancel_job","update_job","set_repeat","wait_for_job","wait_for_completion"}
def provider_of(conversation):
    if not isinstance(conversation,str) or not conversation:return None
    if "|" not in conversation:return "chatgpt"
    p=conversation.split("|",1)[0]
    return p if p in PROVIDERS[1:] else None
def schemas(tools):
    for t in tools:
        if t.name in SCOPED|JOB_TOOLS:
            t.inputSchema["properties"]["provider"]={"type":"string","enum":list(PROVIDERS)+(["all"] if t.name=="list_chats" else [])}
            if t.name=="list_chats":
                t.description += " Provider selection is explicit; optional conversation_id returns only that exact target. Omit conversation_id only when you intend to list every authorized chat for the selected provider."
            elif t.name in JOB_TOOLS:
                t.description += " Provider is derived from the immutable job binding; if supplied, it must match that binding."
            else:
                t.description += " Provider accepts chatgpt, muse, dots, or gemini; when omitted it is inferred from conversation_id (legacy calls default to ChatGPT)."
    return tools
async def execute(adapter,actor,name,args,invoke):
    args=dict(args);explicit=args.pop("provider",None);conv=args.get("conversation_id")
    inferred=provider_of(conv);p=explicit or inferred or "chatgpt"
    def fail(code):return _response({"ok":False,"error":code,"provider":p})
    if p not in PROVIDERS and not(name=="list_chats" and p=="all"):return fail("INVALID_ARGUMENT")
    if conv is not None and inferred!=p:return fail("PROVIDER_MISMATCH")
    if name=="list_chats":
        result=await invoke(name,args);v=result.structuredContent
        if not v.get("ok"):return result
        chats=[]
        for c in v.get("chats",[]):
            actual=provider_of(c.get("conversation_id"))
            if (actual and c.get("provider",actual)==actual and (p=="all" or p==actual)
                    and (conv is None or c.get("conversation_id")==conv)):
                chats.append({**c,"provider":actual})
        return _response({**v,"chats":chats,"provider":p})
    if name in JOB_TOOLS:
        # Derive provider from the authoritative immutable job binding, not caller text.
        try:job=await adapter.queue.get(actor,args["job_id"])
        except Exception:return fail("ROUTE_UNAVAILABLE")
        if job is not None:
            actual=provider_of(job.binding.conversation_id)
            if actual is None or explicit is not None and explicit!=actual:return fail("PROVIDER_MISMATCH")
            p=actual
    if name in ("get_status","list_jobs") and conv is None:
        # Preserve default ChatGPT status for old clients; choose only an
        # unambiguous active conversation when explicit provider is supplied.
        if explicit is not None:
            try:inventory=await adapter.bridge.list_chats(actor)
            except Exception:return fail("ROUTE_UNAVAILABLE")
            matches=[c for c in inventory.get("chats",[]) if c.get("active") is True and provider_of(c.get("conversation_id"))==p]
            if len(matches)!=1:return fail("ROUTE_UNAVAILABLE")
            args["conversation_id"]=matches[0]["conversation_id"]
    result=await invoke(name,args)
    v=result.structuredContent
    if not isinstance(v,dict):return result
    actual=provider_of(v.get("conversation_id"))
    if actual and actual!=p:return fail("PROVIDER_MISMATCH")
    if v.get("provider",p)!=p:return fail("PROVIDER_MISMATCH")
    return _response({**v,"provider":p})
