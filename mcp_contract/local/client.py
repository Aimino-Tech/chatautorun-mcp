"""Existing-gateway ports for the opt-in local native queue transport."""
import asyncio, json, os, socket, stat, struct
from dataclasses import asdict
from pathlib import Path
from mcp_contract.adapter import Adapter, Binding, Job, RequestLookup, RequestConflict, RouteChanged, ProviderResult
from .provider_sdk import ResponseProvider, ResponseRequest
from .protocol import _unique_object

LIMIT=1024*1024

class LocalRPC:
    def __init__(self,path,actor,portable=False):
        self.path=Path(path);self.actor=actor;self.portable=portable

    async def call(self,actor,op,**fields):
        if actor!=self.actor:raise PermissionError()
        if self.portable:
            from .portable import exchange
            result=await asyncio.to_thread(exchange,self.path,actor,{"op":op,**fields})
            return self.checked(result,op)
        parent=self.path.parent.lstat();info=self.path.lstat()
        if (parent.st_uid!=os.getuid() or not stat.S_ISDIR(parent.st_mode) or stat.S_IMODE(parent.st_mode)!=0o700 or
            info.st_uid!=os.getuid() or not stat.S_ISSOCK(info.st_mode) or stat.S_IMODE(info.st_mode)!=0o600):
            raise PermissionError()
        raw=json.dumps({"actor":actor,"command":{"op":op,**fields}},ensure_ascii=True,separators=(",",":")).encode()+b"\n"
        if len(raw)>LIMIT:raise ValueError("size")
        reader,writer=await asyncio.wait_for(asyncio.open_unix_connection(str(self.path),limit=LIMIT),2)
        try:
            peer=writer.get_extra_info("socket").getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12)
            if struct.unpack("3i",peer)[1]!=os.getuid():raise PermissionError()
            writer.write(raw);await asyncio.wait_for(writer.drain(),2)
            line=await asyncio.wait_for(reader.readline(),7)
            if not line.endswith(b"\n") or len(line)>LIMIT:raise ValueError("unconfirmed")
            result=json.loads(line,object_pairs_hook=_unique_object)
            return self.checked(result,op)
        finally:
            writer.close()
            try:await writer.wait_closed()
            except OSError:pass

    @staticmethod
    def checked(result,op):
        if not isinstance(result,dict):raise ValueError("invalid reply")
        if result.get("ok") is not True:
            error=result.get("error")
            if error=="REQUEST_ID_CONFLICT":raise RequestConflict()
            if error=="ROUTE_UNAVAILABLE":raise RouteChanged()
            if error in ("TOO_LATE","UNKNOWN","UNCERTAIN") and op=="cancel":return {"status":error.lower()}
            if op in ("set_repeat","update_job","pause_queue","resume_queue","inspect_queue") and error in ("TOO_LATE","UNKNOWN","UNCERTAIN","INVALID_ARGUMENT","INVALID_REQUEST","QUEUE_UNAVAILABLE","QUEUE_FULL","PAUSE_NOT_OWNED"):return {"ok":False,"error":error}
            raise RuntimeError("queue unavailable")
        return result

def job_from(value):
    if value is None:return None
    return Job(job_id=value["job_id"],binding=Binding(**value["binding"]),digest=value["digest"],
               status=value["status"],actor=value["actor"],request_id=value["request_id"],
               revision=value["revision"],user_message_id=value.get("user_message_id"),
               assistant_message_id=value.get("assistant_message_id"),answer_digest=value.get("answer_digest"))

class LocalBridge:
    def __init__(self,rpc):self.rpc=rpc
    async def status(self,actor):
        try:value=await self.rpc.call(actor,"status")
        except Exception:return {"connected":False,"provider_connected":False,"response_capture_available":False}
        return {"connected":True,"provider_connected":value.get("provider_connected") is True,
                "response_capture_available":value.get("response_capture_available") is True,
                "response_capture_mode":value.get("response_capture_mode")}
    async def selected(self,actor):
        try:return Binding(**(await self.rpc.call(actor,"status"))["binding"])
        except Exception:return None
    async def selected_for(self,actor,conversation_id):
        try:return Binding(**(await self.rpc.call(actor,"status",conversation_id=conversation_id))["binding"])
        except Exception:return None
    async def current(self,actor,binding):
        try:return Binding(**(await self.rpc.call(actor,"status",expected_binding=asdict(binding)))["binding"])==binding
        except Exception:return False
    async def list_chats(self,actor):return await self.rpc.call(actor,"list_chats")

class LocalQueue:
    def __init__(self,rpc):self.rpc=rpc
    async def status(self,actor,binding):return await self.rpc.call(actor,"status",expected_binding=asdict(binding))
    async def lookup_request(self,actor,request_id):
        value=job_from((await self.rpc.call(actor,"lookup",request_id=request_id))["job"])
        return RequestLookup("found",value) if value else RequestLookup("absent")
    async def enqueue_once(self,actor,binding,request_id,digest,prompt):
        return job_from((await self.rpc.call(actor,"enqueue",expected_binding=asdict(binding),
                      conversation_id=binding.conversation_id,request_id=request_id,digest=digest,prompt=prompt))["job"])
    async def get(self,actor,job_id):return job_from((await self.rpc.call(actor,"get",job_id=job_id))["job"])
    async def update_job(self,actor,job_id,**fields):return await self.rpc.call(actor,"update_job",job_id=job_id,**fields)
    async def queue_control(self,actor,op,conversation_id):return await self.rpc.call(actor,op,conversation_id=conversation_id)
    async def set_repeat(self,actor,job_id,repeat_count):return await self.rpc.call(actor,"set_repeat",job_id=job_id,repeat_count=repeat_count)
    async def cancel_if_unclaimed(self,actor,job_id):return (await self.rpc.call(actor,"cancel",job_id=job_id))["status"]
    async def list_jobs(self,actor,binding,limit):return await self.rpc.call(actor,"list",expected_binding=asdict(binding),limit=limit)
    async def shared_response(self,actor,binding,job_id):return await self.rpc.call(actor,"shared_result",expected_binding=asdict(binding),job_id=job_id)
    async def completion(self,actor,binding,job_id):return await self.rpc.call(actor,"completion",expected_binding=asdict(binding),job_id=job_id)
    async def complete_if_current(self,actor,expected,assistant_id,answer_digest):
        value=await self.rpc.call(actor,"complete_response",expected_binding=asdict(expected.binding),
            job_id=expected.job_id,user_message_id=expected.user_message_id,
            assistant_message_id=assistant_id,answer_digest=answer_digest)
        return job_from(value.get("job"))

class LocalResponseSource:
    def __init__(self,rpc):self.rpc=rpc
    async def read(self,request:ResponseRequest):
        try:
            value=await self.rpc.call(request.actor,"response",expected_binding=asdict(request.binding),
                                      user_message_id=request.user_message_id)
        except Exception:
            return ProviderResult("ambiguous")
        if value.get("status") in ("pending","not_available","denied","ambiguous"):
            return ProviderResult(value["status"])
        event=value.get("event")
        if value.get("status")!="completed" or not isinstance(event,dict):
            return ProviderResult("ambiguous")
        if (event.get("event")!="response.captured" or event.get("source")!="extension_dom"
            or event.get("verified_provider_response") is not False
            or event.get("user_message_id")!=request.user_message_id
            or event.get("conversation_id")!=request.binding.conversation_id
            or event.get("binding")!=asdict(request.binding)
            or not isinstance(event.get("answer"),str)
            or not isinstance(event.get("answer_digest"),str)):
            return ProviderResult("ambiguous")
        from hashlib import sha256
        if sha256(event["answer"].encode("utf-8")).hexdigest()!=event["answer_digest"]:
            return ProviderResult("ambiguous")
        return ProviderResult("completed",event["conversation_id"],event["user_message_id"],
            event.get("assistant_message_id"),event["answer"],request.binding,True,
            source="extension_dom",verified_provider_response=False,capture_method="visible_dom")

def local_adapter(path,actor,portable=False):
    rpc=LocalRPC(path,actor,portable)
    return Adapter(LocalBridge(rpc),LocalQueue(rpc),ResponseProvider(LocalResponseSource(rpc)))
