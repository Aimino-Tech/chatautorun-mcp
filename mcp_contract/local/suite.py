"""Local-only orchestration helpers. The extension remains sole queue owner."""
import asyncio
from mcp.types import Tool,ToolAnnotations
from mcp_contract.adapter import ident, valid_text, valid_binding, failure
from mcp_contract.gateway import _response,_schema,_id

EXTRA=("update_job","pause_queue","resume_queue","inspect_queue","set_repeat","list_chats","submit_batch","list_jobs","wait_for_job","send_and_wait","send_and_get_response","wait_for_completion","send_and_wait_for_completion")
TOOLS_LOCAL={"get_status","submit_prompt","get_result","cancel_job",*EXTRA}
def catalog():
    prompt={"type":"string","minLength":1,"maxLength":20000}
    update_schema=_schema({"job_id":_id(),"prompt":prompt,"repeat_count":{"type":"integer","minimum":1,"maximum":50}})
    update_schema["required"]=["job_id"];update_schema["anyOf"]=[{"required":["prompt"]},{"required":["repeat_count"]}]
    jobs_schema=_schema({"limit":{"type":"integer","minimum":1,"maximum":100},"conversation_id":_id()})
    jobs_schema["required"]=["limit"]
    # Provider-wide listing is optional; QA calls can narrow to one exact chat.
    list_chats_schema = _schema({"conversation_id":_id()})
    list_chats_schema["required"] = []
    return [
        Tool(name="update_job",description="Edit the prompt and/or set an absolute repeat count on the same waiting, never-claimed MCP job. Keeps its job ID and FIFO position. No duplicate job. An old submit request ID remains deduplicated against the original text.",inputSchema=update_schema,annotations=ToolAnnotations(readOnlyHint=False,destructiveHint=False,idempotentHint=True,openWorldHint=False)),
        Tool(name="pause_queue",description="Pause future automated sends in the explicitly identified open, authorized conversation (ChatGPT, Dots, Muse or Gemini Agent). Does not interrupt an already claimed send or delete any items.",inputSchema=_schema({"conversation_id":_id()}),annotations=ToolAnnotations(readOnlyHint=False,destructiveHint=False,idempotentHint=True,openWorldHint=False)),
        Tool(name="resume_queue",description="Resume a chat queue paused by MCP, without interrupting or overriding an independent user edit or recovery pause.",inputSchema=_schema({"conversation_id":_id()}),annotations=ToolAnnotations(readOnlyHint=False,destructiveHint=False,idempotentHint=True,openWorldHint=True)),
        Tool(name="inspect_queue",description="Read the ordered current queue of an explicitly identified open saved chat, including native entries, counts, pause state, submit availability and short prompt previews. No conversation history.",inputSchema=_schema({"conversation_id":_id()}),annotations=ToolAnnotations(readOnlyHint=True)),
        Tool(name="set_repeat",description="Set the total repeat count (1–50) on ONE existing waiting MCP queue job before its first send claim. Retains the exact job ID, prompt, position and schedule. Does not create jobs or add to the count. Repeating the same call is idempotent while unclaimed. Returns TOO_LATE after the first claim. Final result is the last iteration's correlated reply.",inputSchema=_schema({"job_id":_id(),"repeat_count":{"type":"integer","minimum":1,"maximum":50}}),annotations=ToolAnnotations(readOnlyHint=False,destructiveHint=False,idempotentHint=True,openWorldHint=False)),
        Tool(name="list_chats",description="List open, authorized conversations across ChatGPT, Dots, Muse and Gemini Agent under the profile-wide MCP grant. Select provider=chatgpt, muse, dots, or gemini; provider=all lists all four. Optional conversation_id filters the result to one exact conversation. No message content.",inputSchema=list_chats_schema,annotations=ToolAnnotations(readOnlyHint=True)),
        Tool(name="send_and_wait_for_completion",description="Submit once using a stable request ID and wait for the exact job's observed completed reply. Metadata only; no response text. Recover with wait_for_completion and the same job ID after timeout.",
             inputSchema=_schema({"conversation_id":_id(),"prompt":prompt,"request_id":_id(),"timeout_seconds":{"type":"integer","minimum":1,"maximum":120}}),
             annotations=ToolAnnotations(readOnlyHint=False,destructiveHint=False,idempotentHint=True,openWorldHint=True)),
        Tool(name="wait_for_completion",description="Wait for the existing extension queue to observe a fresh completed reply for this exact job. Returns metadata only, not assistant text or provider-verified finality. Repeat with the same job ID after timeout; never resends.",
             inputSchema=_schema({"job_id":_id(),"timeout_seconds":{"type":"integer","minimum":1,"maximum":120}}),annotations=ToolAnnotations(readOnlyHint=True)),
        Tool(name="send_and_get_response",description="Send once and return the exact final assistant text captured from the selected supported conversation's rendered DOM (ChatGPT, Dots, Muse or Gemini Agent). Requires a connected response-capture extension; fails before sending if unavailable. The result identifies source=extension_dom and verified_provider_response=false; it is not an authenticated provider/API receipt.",
             inputSchema=_schema({"conversation_id":_id(),"prompt":prompt,"request_id":_id(),"timeout_seconds":{"type":"integer","minimum":1,"maximum":120}}),
             annotations=ToolAnnotations(readOnlyHint=False,destructiveHint=False,idempotentHint=True,openWorldHint=True)),
        Tool(name="send_and_wait",description="Submit once with a stable request ID and poll the same job for up to 120 seconds total. Return the correlated final assistant text when the selected extension captures it; otherwise return explicit delivery/response-unavailable status. Never resubmit automatically.",
             inputSchema=_schema({"conversation_id":_id(),"prompt":prompt,"request_id":_id(),"timeout_seconds":{"type":"integer","minimum":1,"maximum":120}}),
             annotations=ToolAnnotations(readOnlyHint=False,destructiveHint=False,idempotentHint=True,openWorldHint=True)),
        Tool(name="submit_batch",description="Queue up to ten ordered prompts in the explicitly targeted open conversation. Each item needs its own stable request ID. Stops at first error; earlier accepted jobs remain queued. No automatic retries or second scheduler.",
             inputSchema=_schema({"conversation_id":_id(),"items":{"type":"array","minItems":1,"maxItems":10,"items":_schema({"request_id":_id(),"prompt":prompt})}}),
             annotations=ToolAnnotations(readOnlyHint=False,destructiveHint=False,idempotentHint=True,openWorldHint=True)),
        Tool(name="list_jobs",description="List recent MCP job IDs and statuses in an explicit conversation_id, or the selected chat if omitted. Use inspect_queue for the full native FIFO.",
             inputSchema=jobs_schema,annotations=ToolAnnotations(readOnlyHint=True)),
        Tool(name="wait_for_job",description="Wait up to 20 seconds for a job to leave queued/sending. Awaiting_result or uncertain is not an assistant answer. Call again only if needed.",
             inputSchema=_schema({"job_id":_id(),"timeout_seconds":{"type":"integer","minimum":1,"maximum":20}}),annotations=ToolAnnotations(readOnlyHint=True))
    ]

async def execute(adapter,actor,name,args):
    if name in ("pause_queue","resume_queue","inspect_queue"):
        conv=args.get("conversation_id")
        if not ident(conv):return _response(failure("INVALID_ARGUMENT"))
        try:
            r=await adapter.queue.queue_control(actor,name,conv)
            if r.get("ok") and r.get("conversation_id")!=conv:return _response(failure("UNCERTAIN"))
            return _response(r)
        except Exception:return _response(failure("ROUTE_UNAVAILABLE"))
    if name=="update_job":
        job=args.get("job_id");fields={k:v for k,v in args.items() if k in ("prompt","repeat_count")}
        if not ident(job) or not fields or set(args)-{"job_id","prompt","repeat_count"} or ("prompt" in fields and not valid_text(fields["prompt"],20000,80000)) or ("repeat_count" in fields and (type(fields["repeat_count"]) is not int or not 1<=fields["repeat_count"]<=50)):
            return _response(failure("INVALID_ARGUMENT"))
        try:
            r=await adapter.queue.update_job(actor,job,**fields)
            if r.get("ok") and (r.get("job_id")!=job or ("repeat_count" in fields and r.get("repeat_remaining")!=fields["repeat_count"])):
                return _response(failure("UNCERTAIN"))
            return _response(r)
        except Exception:return _response(failure("QUEUE_UNAVAILABLE"))
    if name=="set_repeat":
        job,count=args.get("job_id"),args.get("repeat_count")
        if not ident(job) or type(count) is not int or not 1<=count<=50:return _response(failure("INVALID_ARGUMENT"))
        try:
            r=await adapter.queue.set_repeat(actor,job,count)
            if r.get("ok") and (r.get("job_id")!=job or r.get("repeat_total")!=count or r.get("repeat_remaining")!=count):
                return _response(failure("UNCERTAIN"))
            return _response(r)
        except Exception:return _response(failure("QUEUE_UNAVAILABLE"))
    if name=="list_chats":
        try:return _response(await adapter.bridge.list_chats(actor))
        except Exception:return _response(failure("ROUTE_UNAVAILABLE"))
    if name in ("wait_for_completion","send_and_wait_for_completion"):
        sending=name=="send_and_wait_for_completion"
        job=args.get("job_id");seconds=args.get("timeout_seconds")
        if type(seconds) is not int or not 1<=seconds<=120:return _response(failure("INVALID_ARGUMENT"))
        identity={}
        if sending:
            conv,request,prompt=(args.get(k) for k in ("conversation_id","request_id","prompt"))
            if not ident(conv) or not ident(request) or not valid_text(prompt,20000,80000):
                return _response(failure("INVALID_ARGUMENT"))
            identity={"conversation_id":conv,"request_id":request}
        elif not ident(job):return _response(failure("INVALID_ARGUMENT"))
        dispatched=False
        try:
            async with asyncio.timeout(seconds):
                select_for=getattr(getattr(adapter,"bridge",None),"selected_for",None)
                if sending:b=await select_for(actor,conv) if select_for else await adapter.bridge.selected(actor)
                else:
                    existing=await adapter.queue.get(actor,job)
                    b=existing.binding if existing else None
                if not valid_binding(b) or sending and b.conversation_id!=conv:
                    return _response(failure("ROUTE_UNAVAILABLE"))
                if sending:
                    dispatched=True
                    accepted=await adapter.call(actor,"submit_prompt",{"conversation_id":conv,"request_id":request,"prompt":prompt})
                    if not accepted.get("ok"):return _response({**accepted,**identity,"answer_available":False})
                    job=accepted.get("job_id")
                    if not ident(job):return _response({**failure("ENQUEUE_UNCONFIRMED","uncertain"),**identity,"retry_same_request_id":True,"answer_available":False})
                while True:
                    r=await adapter.queue.completion(actor,b,job)
                    if not await adapter.bridge.current(actor,b):
                        return _response({**failure("ROUTE_UNAVAILABLE"),**identity,"job_id":job,"answer_available":False})
                    if r.get("job_id")!=job or r.get("conversation_id")!=b.conversation_id:
                        return _response({**failure("EVENT_UNCONFIRMED"),**identity,"job_id":job,"answer_available":False})
                    if r.get("status") in ("response_observed","cancelled"):
                        return _response({**r,**identity,"timed_out":False,"answer_available":False})
                    await asyncio.sleep(1)
        except TimeoutError:
            if sending and not ident(job):
                return _response({**failure("ENQUEUE_UNCONFIRMED" if dispatched else "ROUTE_UNAVAILABLE","uncertain"),**identity,
                                  "retry_same_request_id":dispatched,"timed_out":True,"answer_available":False})
            return _response({"ok":True,**identity,"job_id":job,"status":"pending","timed_out":True,"answer_available":False})
        except Exception:
            return _response({**failure("COMPLETION_UNAVAILABLE"),**identity,"job_id":job,"answer_available":False})
    if name=="get_status":
        if "conversation_id" in args:
            conv=args["conversation_id"]
            if not ident(conv) or set(args)!={"conversation_id"}:return _response(failure("INVALID_ARGUMENT"))
            try:
                b=await adapter.bridge.selected_for(actor,conv)
                if not valid_binding(b) or b.conversation_id!=conv:return _response(failure("ROUTE_UNAVAILABLE"))
                q=await adapter.queue.status(actor,b)
                if not await adapter.bridge.current(actor,b) or q.get("binding")!=dict(session_id=b.session_id,tab_id=b.tab_id,conversation_id=b.conversation_id,document_id=b.document_id):return _response(failure("ROUTE_UNAVAILABLE"))
                value={"ok":True,"gateway_connected":True,"conversation_id":conv,"session_id":b.session_id,"tab_id":b.tab_id,"extension_version":q.get("extension_version"),"queue_status":q.get("status"),"queue_count":q.get("count"),"can_submit":q.get("can_submit") is True,"can_dispatch":q.get("can_dispatch") is True,"provider_connected":q.get("provider_connected") is True,"response_capture_available":q.get("response_capture_available") is True,"response_capture_mode":q.get("response_capture_mode")}
            except Exception:return _response(failure("ROUTE_UNAVAILABLE"))
        else:value=await adapter.call(actor,name,args)
        return _response({**value,"can_submit":bool(value.get("gateway_connected") and value.get("conversation_id") and value.get("can_submit",value.get("queue_status") not in ("paused","unknown"))),
                          "can_read_responses":value.get("provider_connected") is True or value.get("response_capture_available") is True})
    if name in ("send_and_wait","send_and_get_response"):
        strict=name=="send_and_get_response"
        conv,request,prompt,seconds=(args.get(k) for k in ("conversation_id","request_id","prompt","timeout_seconds"))
        if not ident(conv) or not ident(request) or not valid_text(prompt,20000,80000) or type(seconds) is not int or not 1<=seconds<=120:
            return _response(failure("INVALID_ARGUMENT"))
        job=None;last=None
        identity={"conversation_id":conv,"request_id":request}
        try:
            async with asyncio.timeout(seconds):
                if strict:
                    select_for=getattr(getattr(adapter,"bridge",None),"selected_for",None)
                    if select_for:
                        selected=await select_for(actor,conv)
                        capability=await adapter.queue.status(actor,selected) if selected else {}
                        capability={**capability,"ok":bool(selected),"conversation_id":selected.conversation_id if selected else None}
                    else:capability=await adapter.call(actor,"get_status",{})
                    if capability.get("ok") is not True or capability.get("conversation_id")!=conv:
                        return _response({**failure("ROUTE_UNAVAILABLE"),**identity,"submitted":False,"answer_available":False})
                    if capability.get("provider_connected") is not True and capability.get("response_capture_available") is not True:
                        return _response({**failure("RESPONSE_CAPTURE_UNAVAILABLE"),**identity,"submitted":False,"answer_available":False})
                accepted=await adapter.call(actor,"submit_prompt",{"conversation_id":conv,"request_id":request,"prompt":prompt})
                if not accepted.get("ok"):return _response({**accepted,**identity,"answer_available":False})
                job=accepted.get("job_id")
                if not ident(job):return _response({**failure("ENQUEUE_UNCONFIRMED","uncertain"),**identity,"answer_available":False})
                last=accepted
                while True:
                    last=await adapter.call(actor,"get_result",{"job_id":job})
                    status=last.get("status")
                    provider=last.get("provider_status")
                    # Only adapter-correlated final responses can carry answer text.
                    if last.get("ok") and status=="completed" and last.get("conversation_id")==conv and valid_text(last.get("answer"),100000,256000):
                        return _response({**last,**identity,"job_id":job,"answer_available":True,"timed_out":False})
                    if (not last.get("ok") or status not in ("queued","sending","awaiting_result")
                        or (status=="awaiting_result" and provider!="pending")):
                        safe={k:v for k,v in last.items() if k!="answer"}
                        if status=="completed":safe.update(failure("RESPONSE_UNCONFIRMED","uncertain"))
                        elif strict and safe.get("ok"):safe.update(failure("RESPONSE_NOT_AVAILABLE",status))
                        return _response({**safe,**identity,"job_id":job,"answer_available":False,"timed_out":False,
                                          "response_status":"unavailable" if provider in ("not_available","denied") else "unconfirmed"})
                    await asyncio.sleep(1)
        except TimeoutError:
            if job is None:
                return _response({**failure("ENQUEUE_UNCONFIRMED","uncertain"),**identity,
                                  "answer_available":False,"timed_out":True,"retry_same_request_id":True})
            return _response({"ok":not strict,**({"error":"RESPONSE_WAIT_TIMEOUT"} if strict else {}),**identity,"job_id":job,
                              "status":last.get("status","unknown") if last else "unknown",
                              "answer_available":False,"response_status":"pending","timed_out":True})
    if name=="submit_batch":
        items=args.get("items");conv=args.get("conversation_id")
        if not ident(conv) or not isinstance(items,list) or not 1<=len(items)<=10:
            return _response(failure("INVALID_ARGUMENT"))
        if any(not isinstance(x,dict) or set(x)!={"request_id","prompt"} or not ident(x["request_id"]) or not valid_text(x["prompt"],20000,80000) for x in items):
            return _response(failure("INVALID_ARGUMENT"))
        if len({x["request_id"] for x in items})!=len(items) or sum(len(x["prompt"].encode()) for x in items)>60000:
            return _response(failure("INVALID_ARGUMENT"))
        result=[]
        for i,item in enumerate(items):
            value=await adapter.call(actor,"submit_prompt",{"conversation_id":conv,**item})
            result.append({"request_id":item["request_id"],**value})
            if not value.get("ok"):
                return _response({"ok":False,"error":"BATCH_STOPPED","accepted_count":i,
                                  "results":result,"not_attempted":len(items)-i-1})
        return _response({"ok":True,"accepted_count":len(result),"results":result})
    if name=="list_jobs":
        limit=args.get("limit")
        if type(limit) is not int or not 1<=limit<=100:return _response(failure("INVALID_ARGUMENT"))
        try:
            conv=args.get("conversation_id")
            if "conversation_id" in args and not ident(conv):return _response(failure("INVALID_ARGUMENT"))
            b=await adapter.bridge.selected_for(actor,conv) if conv else await adapter.bridge.selected(actor)
            if not valid_binding(b) or (conv and b.conversation_id!=conv):return _response(failure("ROUTE_UNAVAILABLE"))
            value=await adapter.queue.list_jobs(actor,b,limit)
            if value.get("conversation_id")!=b.conversation_id:return _response(failure("ROUTE_UNAVAILABLE"))
            if not await adapter.bridge.current(actor,b):return _response(failure("ROUTE_UNAVAILABLE"))
            return _response(value)
        except Exception:return _response(failure("QUEUE_UNAVAILABLE"))
    if name=="wait_for_job":
        job=args.get("job_id");seconds=args.get("timeout_seconds")
        if not ident(job) or type(seconds) is not int or not 1<=seconds<=20:return _response(failure("INVALID_ARGUMENT"))
        last=None
        try:
            async with asyncio.timeout(seconds):
                while True:
                    last=await adapter.call(actor,"get_result",{"job_id":job})
                    if not last.get("ok") or last.get("status") not in ("queued","sending"):
                        return _response({**last,"timed_out":False})
                    await asyncio.sleep(1)
        except TimeoutError:
            return _response({"ok":True,"status":last.get("status","unknown") if last else "unknown","timed_out":True})
    return None
