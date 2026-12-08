"""Adversarial port tests: synthetic data only, no live browser or sender."""
import asyncio
from dataclasses import replace
import json
import unittest

from mcp_contract.adapter import Adapter, Binding, ProviderResult, RequestLookup, MAX_ANSWER_BYTES
from mcp_contract import test_adapter as fixtures

class Adversarial(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.b=fixtures.MockBrowserSkillBridge()
        self.q=fixtures.MockQueue(self.b,fixtures.FakeClock())
        self.p=fixtures.MockConversationProvider()
        self.a=Adapter(self.b,self.q,self.p,timeout=1)
        self.args={"conversation_id":"chat-a","prompt":"synthetic prompt","request_id":"r"}
    async def submit(self,**kwargs):
        return await self.a.call("owner","submit_prompt",{**self.args,**kwargs})
    async def result(self,j):
        return await self.a.call("owner","get_result",{"job_id":j})
    async def cancel(self,j):
        return await self.a.call("owner","cancel_job",{"job_id":j})
    async def ready(self):
        j=(await self.submit())["job_id"];self.q.move(j,"awaiting_result","u1")
        self.p.value=ProviderResult("completed","chat-a","u1","a1","answer",self.b.choice,True)
        return j
    async def test_invalid_prompt_and_ids_no_queue_write(self):
        for p in ("","   ","\u200b\u200d","\x00text","\ud800","x"*20001,42):
            self.assertEqual((await self.submit(prompt=p))["error"],"INVALID_ARGUMENT")
        for key in (" ", "x\ny", "x"*221, 42):
            self.assertEqual((await self.submit(request_id=key))["error"],"INVALID_ARGUMENT")
        self.assertEqual(self.q.calls,0)
    async def test_raw_prompt_whitespace_conflict_preserved(self):
        j=await self.submit(prompt="  code\n  body")
        self.assertTrue(j["ok"])
        self.assertEqual((await self.submit(prompt="code\n  body"))["error"],"REQUEST_ID_CONFLICT")
    async def test_pending_reservation_survives_adapter_restart_and_route_switch(self):
        self.q.timeout_pending=True
        first=await self.submit()
        self.assertEqual(first["status"],"uncertain")
        self.a=Adapter(self.b,self.q,self.p)
        self.b.choice=self.b.tabs[1]
        for _ in range(10):
            self.assertEqual((await self.submit())["error"],"ENQUEUE_UNCONFIRMED")
        self.assertEqual((await self.submit(prompt="different"))["error"],"REQUEST_ID_CONFLICT")
        self.assertEqual(self.q.calls,1);self.assertFalse(self.q.jobs)
    async def test_invalid_lookup_does_not_dispatch(self):
        async def lookup(*args):return RequestLookup("absent",object())
        self.q.lookup_request=lookup
        self.assertEqual((await self.submit())["status"],"uncertain")
        self.assertEqual(self.q.calls,0)
    async def test_lookup_wrong_actor_and_request_does_not_leak(self):
        j=(await self.submit())["job_id"]
        existing=await self.q.get("owner",j)
        async def lookup(*args):return RequestLookup("found",replace(existing,actor="other"))
        self.q.lookup_request=lookup
        self.assertNotIn("job_id",await self.submit())
        async def wrong_get(*args):return replace(existing,job_id="wrong-id")
        self.q.get=wrong_get
        self.assertNotIn("answer",await self.result(j))
        self.assertEqual((await self.cancel(j))["status"],"uncertain")
    async def test_streaming_pending_not_final_and_exact_binding(self):
        j=await self.ready()
        for v in (replace(self.p.value,status="pending"),replace(self.p.value,final=False),
                  replace(self.p.value,binding=self.b.tabs[1]),replace(self.p.value,assistant_message_id="u1")):
            self.p.value=v;r=await self.result(j)
            self.assertNotIn("answer",r)
        self.assertEqual((await self.q.get("owner",j)).status,"awaiting_result")
    async def test_receipt_changed_while_provider_waits(self):
        j=await self.ready();value=self.p.value
        async def provider(*args):
            self.q.move(j,"awaiting_result","u2")
            return value
        self.p.result=provider
        self.assertEqual((await self.result(j))["status"],"uncertain")
    async def test_route_switch_during_provider_call(self):
        j=await self.ready();value=self.p.value
        async def provider(*args):
            self.b.choice=self.b.tabs[1]
            return value
        self.p.result=provider
        self.assertNotIn("answer",await self.result(j))
    async def test_claim_wins_cancel_race(self):
        j=(await self.submit())["job_id"];original=self.q.cancel_if_unclaimed
        async def race(actor,job):
            self.q.move(job,"claimed")
            return await original(actor,job)
        self.q.cancel_if_unclaimed=race
        self.assertEqual((await self.cancel(j))["status"],"too_late")
        self.assertEqual((await self.result(j))["status"],"sending")
    async def test_completion_metadata_and_regeneration(self):
        j=await self.ready()
        first=await self.result(j)
        self.assertEqual(first["status"],"completed")
        receipt=await self.q.get("owner",j)
        self.assertEqual(receipt.assistant_message_id,"a1")
        self.assertFalse(hasattr(receipt,"answer"))
        self.assertEqual(len(receipt.answer_digest),64)
        self.assertEqual(await self.result(j),first)
        self.p.value=replace(self.p.value,answer="edited response")
        self.assertNotIn("answer",await self.result(j))
        self.p.value=replace(self.p.value,assistant_message_id="regenerated",answer="other response")
        self.assertNotIn("answer",await self.result(j))
    async def test_completion_cas_rejects_concurrent_change(self):
        j=await self.ready();original=self.q.complete_if_current
        async def race(actor,expected,assistant_id,answer_digest):
            self.q.move(j,"uncertain")
            return await original(actor,expected,assistant_id,answer_digest)
        self.q.complete_if_current=race
        self.assertNotIn("answer",await self.result(j))
    async def test_invalid_status_metadata_redacted(self):
        self.b.choice=Binding("session-1","tab-1","chat-a","bad\nmetadata")
        self.b.tabs[0]=self.b.choice
        r=await self.a.call("owner","get_status",{})
        self.assertIsNone(r["conversation_id"])
        self.assertNotIn("metadata",json.dumps(r))
    async def test_dependency_timeout_after_dispatch_reconciles(self):
        self.a=Adapter(self.b,self.q,self.p,timeout=.025)
        original=self.q.enqueue_once
        async def slow(*args):
            await original(*args)
            await asyncio.sleep(5)
        self.q.enqueue_once=slow
        first=await self.submit()
        self.assertTrue(first["ok"])
        self.assertEqual(await self.submit(),first)
        self.assertEqual(self.q.calls,1)
    async def test_dispatched_timeout_without_commit_reservation(self):
        self.a=Adapter(self.b,self.q,self.p,timeout=.025)
        async def slow(actor,b,r,d,p):
            self.q.calls+=1;self.q.reservations[actor,r]=d
            await asyncio.sleep(5)
        self.q.enqueue_once=slow
        self.assertEqual((await self.submit())["status"],"uncertain")
        self.assertEqual((await self.submit())["status"],"uncertain")
        self.assertEqual(self.q.calls,1)
    async def test_large_exact_result_and_oversize_no_truncation(self):
        j=await self.ready()
        original=self.p.value
        body="```python\n"+"def f(): return 12345\n"*3500+"```"
        self.p.value=replace(original,answer="🙂"*70000)
        self.assertGreater(len(self.p.value.answer.encode()),MAX_ANSWER_BYTES)
        self.assertNotIn("answer",await self.result(j))
        self.p.value=replace(original,answer=body)
        r=await self.result(j)
        self.assertEqual(r["answer"],body)
    async def test_parallel_idempotency_cross_actor(self):
        results=await asyncio.gather(*(self.submit() for _ in range(32)))
        self.assertEqual(len({x["job_id"] for x in results}),1)
        self.assertEqual(len(self.q.jobs),1)
        other=await self.a.call("other","submit_prompt",self.args)
        self.assertNotEqual(other["job_id"],results[0]["job_id"])
        self.assertEqual((await self.a.call("other","get_result",{"job_id":results[0]["job_id"]}))["status"],"unknown")
    async def test_240_turns_with_route_churn_streaming_and_restarts(self):
        ids=set()
        for i in range(240):
            self.b.choice=self.b.tabs[i%2]
            b=self.b.choice
            if i%8==0:
                self.b.connected=False
                self.assertIsNone((await self.a.call("owner","get_status",{}))["session_id"])
                self.a=Adapter(self.b,self.q,self.p)
                self.b.connected=True
            args={"conversation_id":b.conversation_id,"request_id":f"stress-{i}",
                  "prompt":"code:\n"+"x=123\n"*1500 if i%12==0 else f"message {i}"}
            first=await self.submit(**args)
            j=first["job_id"];self.assertNotIn(j,ids);ids.add(j)
            self.assertEqual((await self.submit(**args))["job_id"],j)
            self.q.move(j,"claimed")
            self.assertEqual((await self.cancel(j))["status"],"too_late")
            self.q.move(j,"sent_confirmed",f"user-{i}")
            self.p.value=ProviderResult("pending",answer="partial")
            self.assertNotIn("answer",await self.result(j))
            body="result "+str(i)
            self.p.value=ProviderResult("completed",b.conversation_id,f"user-{i}",f"assistant-{i}",body,b,True)
            self.assertEqual((await self.result(j))["answer"],body)
        self.assertEqual(len(ids),240)
        self.assertEqual(len(self.q.jobs),240)
        self.assertEqual(self.q.calls,240)
        self.assertTrue(all(j.status=="completed" for j in self.q.jobs.values()))
        self.assertFalse(hasattr(self.a,"__dict__"))
