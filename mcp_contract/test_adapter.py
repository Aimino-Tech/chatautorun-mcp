"""Synthetic fixtures only. No browser, network, API key or live data."""
import asyncio
import json
import unittest
from dataclasses import replace
from mcp_contract.adapter import Adapter, Binding, Job, ProviderResult, RequestConflict, RouteChanged, TOOLS, RequestLookup

class FakeClock:
    now=0
    def advance(self): self.now+=1; return self.now

class MockBrowserSkillBridge:
    def __init__(self):
        self.connected=True
        self.tabs=[Binding("session-1","tab-1","chat-a","doc-1"),Binding("session-1","tab-2","chat-b","doc-2")]
        self.choice=self.tabs[0]
    async def status(self,actor): return {"connected":self.connected,"provider_connected":True,"raw":"SECRET"}
    async def selected(self,actor): return self.choice if self.connected else None
    async def current(self,actor,b): return self.connected and b==self.choice and b in self.tabs

class MockQueue:
    def __init__(self,bridge,clock):
        self.bridge,self.clock=bridge,clock
        self.jobs={}; self.requests={}; self.calls=0; self.timeout=False; self.stale=False
        self.lock=asyncio.Lock(); self.reservations={}; self.timeout_pending=False
    async def status(self,actor,b):
        return {"status":"idle","count":sum(a==actor and j.binding==b and j.status=="queued" for (a,_),j in self.jobs.items()),"extension_version":"1.8.64","raw":"SECRET"}
    async def by_request(self,actor,r): return self.jobs.get((actor,self.requests.get((actor,r))))
    async def lookup_request(self,actor,r):
        j=await self.by_request(actor,r)
        return RequestLookup("found",j) if j else RequestLookup("pending",digest=self.reservations[actor,r]) if (actor,r) in self.reservations else RequestLookup("absent")
    async def enqueue_once(self,actor,b,r,d,p):
        async with self.lock:
            self.calls+=1
            existing=await self.by_request(actor,r)
            if existing:
                if existing.digest!=d: raise RequestConflict()
                return existing
            if self.stale or not await self.bridge.current(actor,b): raise RouteChanged()
            if (actor,r) in self.reservations: raise TimeoutError("pending reservation")
            if self.timeout_pending:
                self.reservations[actor,r]=d; raise TimeoutError("pending reservation")
            j=Job("queue-"+str(self.clock.advance()),b,d,"queued",actor=actor,request_id=r,revision=1)
            self.jobs[actor,j.job_id]=j;self.requests[actor,r]=j.job_id
            if self.timeout: raise TimeoutError("SECRET transcript cookie")
            return j
    async def get(self,actor,j): return self.jobs.get((actor,j))
    async def complete_if_current(self,actor,expected,assistant_id,answer_digest):
        async with self.lock:
            old=await self.get(actor,expected.job_id)
            if old!=expected or not await self.bridge.current(actor,expected.binding):return None
            new=replace(old,status="completed",assistant_message_id=assistant_id,answer_digest=answer_digest,revision=old.revision+1)
            self.jobs[actor,old.job_id]=new
            return new
    async def cancel_if_unclaimed(self,actor,j):
        async with self.lock:
            old=await self.get(actor,j)
            if not old:return "unknown"
            if old.status=="cancelled":return "cancelled"
            if old.status!="queued":return "uncertain" if old.status=="uncertain" else "too_late"
            self.jobs[actor,j]=replace(old,status="cancelled",revision=old.revision+1);return "cancelled"
    def move(self,j,status,uid=None):
        self.jobs["owner",j]=replace(self.jobs["owner",j],status=status,user_message_id=uid,revision=self.jobs["owner",j].revision+1)

class MockConversationProvider:
    def __init__(self):self.value=ProviderResult("pending");self.calls=0;self.throw=False
    async def result(self,actor,b,uid):
        self.calls+=1
        if self.throw:raise RuntimeError("SECRET cookie token raw transcript stack")
        return self.value

class Contract(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.b=MockBrowserSkillBridge();self.q=MockQueue(self.b,FakeClock());self.p=MockConversationProvider()
        self.a=Adapter(self.b,self.q,self.p)
        self.args={"conversation_id":"chat-a","prompt":"Synthetic prompt","request_id":"r1"}
    async def call(self,tool,args=None,actor="owner"):
        return await self.a.call(actor,tool,args if args is not None else {})
    async def submit(self,**kw):return await self.call("submit_prompt",{**self.args,**kw})
    async def job(self):return (await self.submit())["job_id"]
    async def test_disconnected_and_no_session(self):
        self.b.connected=False
        self.assertIsNone((await self.call("get_status"))["session_id"])
        self.assertEqual((await self.submit())["error"],"ROUTE_UNAVAILABLE")
        self.b.connected=True;self.b.choice=None
        self.assertIsNone((await self.call("get_status"))["tab_id"])
    async def test_status_explicit_selected_among_tabs(self):
        self.b.choice=self.b.tabs[1];r=await self.call("get_status")
        self.assertEqual((r["session_id"],r["tab_id"],r["conversation_id"]),("session-1","tab-2","chat-b"))
        self.assertNotIn("SECRET",json.dumps(r))
    async def test_submit_exactly_one(self):
        j=await self.job();self.assertEqual(j,"queue-1");self.assertEqual(len(self.q.jobs),1)

    async def test_dots_conversation_id_with_tilde_is_valid_and_submittable(self):
        dots=Binding("session-1","tab-dots","dots|user~thread","doc-dots")
        self.b.tabs=[dots];self.b.choice=dots
        status=await self.call("get_status")
        self.assertEqual(status["conversation_id"],dots.conversation_id)
        result=await self.submit(conversation_id=dots.conversation_id,request_id="dots-001")
        self.assertEqual(result["status"],"queued")
        self.assertEqual(result["job_id"],"queue-1")
    async def test_same_request(self):
        a,b=await asyncio.gather(self.submit(),self.submit())
        self.assertEqual(a["job_id"],b["job_id"]);self.assertEqual(len(self.q.jobs),1)
    async def test_conflicting_request(self):
        await self.job();self.assertEqual((await self.submit(prompt="other"))["error"],"REQUEST_ID_CONFLICT")
    async def test_wrong_route_stale(self):
        self.assertEqual((await self.submit(conversation_id="chat-b"))["error"],"ROUTE_UNAVAILABLE")
        self.q.stale=True;self.assertEqual((await self.submit())["error"],"ROUTE_UNAVAILABLE")
        self.assertEqual(len(self.q.jobs),0)
    async def test_exact_pair_only(self):
        j=await self.job()
        self.assertEqual((await self.call("get_result",{"job_id":j}))["status"],"queued")
        self.assertEqual(self.p.calls,0)
        self.q.move(j,"awaiting_result","user-1")
        self.assertEqual((await self.call("get_result",{"job_id":j}))["provider_status"],"pending")
        self.p.value=ProviderResult("completed","chat-a","user-1","assistant-1","Synthetic answer",self.b.choice,True)
        r=await self.call("get_result",{"job_id":j})
        self.assertEqual(r["answer"],"Synthetic answer");self.assertEqual(r["status"],"completed")
    async def test_ambiguity_wrong_result_no_body(self):
        j=await self.job();self.q.move(j,"awaiting_result","user-1")
        for v in [ProviderResult("ambiguous",answer="SECRET"),ProviderResult("completed","chat-b","user-1","a","SECRET"),ProviderResult("completed","chat-a","other","a","SECRET"),ProviderResult("denied",answer="SECRET"),ProviderResult("not_available",answer="SECRET")]:
            self.p.value=v;r=await self.call("get_result",{"job_id":j})
            self.assertNotIn("answer",r);self.assertNotIn("SECRET",json.dumps(r))
    async def test_cancel_before_after_claim(self):
        j=await self.job();self.assertEqual((await self.call("cancel_job",{"job_id":j}))["status"],"cancelled")
        j=(await self.submit(request_id="r2"))["job_id"];self.q.move(j,"sending")
        self.assertEqual((await self.call("cancel_job",{"job_id":j}))["status"],"too_late")
    async def test_timeout_reconciles(self):
        self.q.timeout=True;j=await self.job()
        self.assertEqual((await self.submit())["job_id"],j)
        self.assertEqual(self.q.calls,1);self.assertEqual(len(self.q.jobs),1)
    async def test_restart_reconnect(self):
        j=await self.job();self.b.connected=False
        self.a=Adapter(self.b,self.q,self.p)
        self.assertEqual((await self.submit())["job_id"],j)
        self.b.connected=True
        self.assertEqual((await self.call("get_result",{"job_id":j}))["status"],"queued")
        self.assertEqual(len(self.q.jobs),1)
    async def test_redaction_and_actor_scope(self):
        j=await self.job();self.q.move(j,"awaiting_result","user-1");self.p.throw=True
        r=await self.call("get_result",{"job_id":j});self.assertNotIn("SECRET",json.dumps(r));self.assertNotIn("answer",r)
        self.assertEqual((await self.call("get_result",{"job_id":j},actor="other"))["status"],"unknown")
        self.assertEqual(len(TOOLS),4)
        self.assertEqual((await self.call("list_chatgpt_tabs"))["error"],"INVALID_REQUEST")
        self.assertEqual((await self.call("submit_prompt",{**self.args,"actor":"other"}))["error"],"INVALID_ARGUMENT")
    async def test_result_rejects_changed_document(self):
        j=await self.job();self.q.move(j,"awaiting_result","user-1")
        self.b.choice=replace(self.b.choice,document_id="new-doc");self.b.tabs[0]=self.b.choice
        self.p.value=ProviderResult("completed","chat-a","user-1","assistant-1","SECRET")
        r=await self.call("get_result",{"job_id":j});self.assertNotIn("answer",r);self.assertEqual(self.p.calls,0)
