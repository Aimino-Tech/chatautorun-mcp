"""Local orchestration behavior without a second queue."""
import unittest
from mcp_contract.local.suite import execute
class Fake:
    def __init__(self):self.calls=[]
    async def call(self,actor,name,args):
        self.calls.append((name,args))
        if name=="get_status":return {"ok":True,"gateway_connected":True,"conversation_id":"a","provider_connected":False}
        if name=="get_result":return {"ok":True,"status":"queued"}
        if args["request_id"]=="reject":return {"ok":False,"error":"ROUTE_UNAVAILABLE"}
        return {"ok":True,"job_id":args["request_id"],"status":"queued"}

class LocalSuite(unittest.IsolatedAsyncioTestCase):
    async def test_status_separates_sending_and_reading(self):
        f=Fake();r=(await execute(f,"actor","get_status",{})).structuredContent
        self.assertTrue(r["can_submit"]);self.assertFalse(r["can_read_responses"])
    async def test_batch_prevalidates_entire_input(self):
        f=Fake()
        r=(await execute(f,"actor","submit_batch",{"conversation_id":"a","items":[{"request_id":"one","prompt":"valid"},{"request_id":"one","prompt":"dup"}]})).structuredContent
        self.assertFalse(r["ok"]);self.assertEqual(f.calls,[])
    async def test_partial_batch_stops_without_retry(self):
        f=Fake();items=[{"request_id":i,"prompt":"prompt"} for i in ("first","reject","third")]
        r=(await execute(f,"actor","submit_batch",{"conversation_id":"a","items":items})).structuredContent
        self.assertEqual(r["accepted_count"],1);self.assertEqual(r["not_attempted"],1)
        self.assertEqual(len(f.calls),2)
    async def test_wait_timeout_does_not_resubmit(self):
        f=Fake();r=(await execute(f,"actor","wait_for_job",{"job_id":"j","timeout_seconds":1})).structuredContent
        self.assertTrue(r["timed_out"]);self.assertEqual(r["status"],"queued")
        self.assertTrue(all(x[0]=="get_result" for x in f.calls))

    async def test_send_wait_timeout_only_submits_once(self):
        f=Fake()
        r=(await execute(f,"actor","send_and_wait",{"conversation_id":"a","request_id":"first","prompt":"prompt","timeout_seconds":1})).structuredContent
        self.assertTrue(r["timed_out"])
        self.assertEqual(r["job_id"],"first")
        self.assertFalse(r["answer_available"])
        self.assertEqual(sum(n=="submit_prompt" for n,_ in f.calls),1)
        self.assertGreaterEqual(sum(n=="get_result" for n,_ in f.calls),1)

    async def test_send_wait_reports_no_provider_without_false_completion(self):
        class Missing(Fake):
            async def call(self,actor,name,args):
                if name=="get_result":return {"ok":True,"status":"awaiting_result","provider_status":"not_available"}
                return await super().call(actor,name,args)
        r=(await execute(Missing(),"actor","send_and_wait",{"conversation_id":"a","request_id":"first","prompt":"prompt","timeout_seconds":3})).structuredContent
        self.assertEqual(r["status"],"awaiting_result")
        self.assertEqual(r["response_status"],"unavailable")
        self.assertFalse(r["answer_available"])
        self.assertNotIn("answer",r)

    async def test_send_wait_correlated_answer_fixture(self):
        class Completed(Fake):
            async def call(self,actor,name,args):
                if name=="get_result":return {"ok":True,"status":"completed","conversation_id":"a","answer":"Exact synthetic answer"}
                return await super().call(actor,name,args)
        r=(await execute(Completed(),"actor","send_and_wait",{"conversation_id":"a","request_id":"first","prompt":"prompt","timeout_seconds":3})).structuredContent
        self.assertTrue(r["answer_available"])
        self.assertEqual(r["answer"],"Exact synthetic answer")

    async def test_send_wait_rejected_submission_does_not_poll(self):
        f=Fake()
        r=(await execute(f,"actor","send_and_wait",{"conversation_id":"a","request_id":"reject","prompt":"prompt","timeout_seconds":3})).structuredContent
        self.assertFalse(r["ok"])
        self.assertEqual(len(f.calls),1)

    async def test_send_wait_never_reports_wrong_conversation_completed(self):
        class Wrong(Fake):
            async def call(self,actor,name,args):
                if name=="get_result":return {"ok":True,"status":"completed","conversation_id":"other","answer":"Wrong answer"}
                return await super().call(actor,name,args)
        r=(await execute(Wrong(),"actor","send_and_wait",{"conversation_id":"a","request_id":"first","prompt":"prompt","timeout_seconds":3})).structuredContent
        self.assertFalse(r["ok"])
        self.assertEqual(r["status"],"uncertain")
        self.assertNotIn("answer",r)

    async def test_strict_response_command_never_sends_without_provider(self):
        f=Fake()
        r=(await execute(f,"actor","send_and_get_response",{"conversation_id":"a","request_id":"first","prompt":"prompt","timeout_seconds":3})).structuredContent
        self.assertEqual(r["error"],"RESPONSE_CAPTURE_UNAVAILABLE")
        self.assertFalse(r["submitted"])
        self.assertEqual([n for n,_ in f.calls],["get_status"])

    async def test_strict_response_requires_actual_correlated_answer(self):
        class Provider(Fake):
            async def call(self,actor,name,args):
                if name=="get_status":
                    return {**(await super().call(actor,name,args)),"provider_connected":True}
                if name=="get_result":
                    return {"ok":True,"status":"completed","conversation_id":"a","answer":"Synthetic verified answer"}
                return await super().call(actor,name,args)
        r=(await execute(Provider(),"actor","send_and_get_response",{"conversation_id":"a","request_id":"first","prompt":"prompt","timeout_seconds":3})).structuredContent
        self.assertTrue(r["answer_available"])
        self.assertEqual(r["answer"],"Synthetic verified answer")

    async def test_edit_pause_repeat_tools_validate_and_route(self):
        from mcp_contract.local.suite import catalog
        from mcp_contract.local.protocol import checked_request
        import json
        class Queue:
            def __init__(self):self.calls=[]
            async def update_job(self,actor,job_id,**fields):
                self.calls.append((actor,job_id,fields))
                return {"ok":True,"job_id":job_id,"repeat_remaining":fields.get("repeat_count",1)}
            async def queue_control(self,actor,op,conv):
                self.calls.append((actor,op,conv));return {"ok":True,"conversation_id":conv}
        f=Fake();f.queue=Queue()
        for args in ({"job_id":"j"},{"job_id":"j","repeat_count":True},{"job_id":"j","prompt":""},{"job_id":"j","repeat_count":51}):
            self.assertFalse((await execute(f,"actor","update_job",args)).structuredContent["ok"])
        self.assertEqual(f.queue.calls,[])
        args={"job_id":"j","prompt":"updated","repeat_count":5}
        self.assertTrue((await execute(f,"actor","update_job",args)).structuredContent["ok"])
        for op in ("pause_queue","resume_queue","inspect_queue"):
            self.assertTrue((await execute(f,"actor",op,{"conversation_id":"chat-a"})).structuredContent["ok"])
        self.assertEqual(checked_request(json.dumps({"actor":"actor","command":{"op":"update_job",**args}}),"actor")["repeat_count"],5)
        self.assertIn("update_job",{t.name for t in catalog()})

    async def test_explicit_status_and_jobs_do_not_use_active_chat(self):
        from mcp_contract.adapter import Binding
        from dataclasses import asdict
        b=Binding(session_id="s",tab_id="t",conversation_id="target",document_id="d")
        class Bridge:
            async def selected_for(self,actor,conv):return b if conv=="target" else None
            async def selected(self,actor):raise AssertionError("active chat must not be used")
            async def current(self,actor,binding):return binding==b
        class Queue:
            async def status(self,actor,binding):return {"binding":asdict(binding),"status":"paused","count":3,"can_submit":False}
            async def list_jobs(self,actor,binding,limit):return {"ok":True,"conversation_id":binding.conversation_id,"jobs":[]}
        f=Fake();f.bridge=Bridge();f.queue=Queue()
        r=(await execute(f,"actor","get_status",{"conversation_id":"target"})).structuredContent
        self.assertEqual(r["conversation_id"],"target");self.assertFalse(r["can_submit"]);self.assertEqual(r["queue_count"],3)
        r=(await execute(f,"actor","list_jobs",{"conversation_id":"target","limit":10})).structuredContent
        self.assertEqual(r["conversation_id"],"target")
        for op,args in (("get_status",{}),("list_jobs",{"limit":10})):
            r=(await execute(f,"actor",op,{"conversation_id":"missing",**args})).structuredContent
            self.assertEqual(r["error"],"ROUTE_UNAVAILABLE")
