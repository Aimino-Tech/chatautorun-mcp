"""Fast CLI regressions: routing, timeout budget, and real MCP SDK contract."""
import contextlib
import io
import json
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from mcp_contract.local import check
from mcp_contract.local.suite import TOOLS_LOCAL


class CheckClientTests(unittest.IsolatedAsyncioTestCase):
    async def test_sdk_receives_per_call_budget_without_extending_handshake(self):
        class Session:
            def __init__(self, read, write, read_timeout_seconds):
                self.initial = read_timeout_seconds
                self.initialize=AsyncMock()
                self.list_tools=AsyncMock(return_value=SimpleNamespace(tools=[SimpleNamespace(name=x) for x in TOOLS_LOCAL]))
                self.call_tool=AsyncMock(return_value=SimpleNamespace(structuredContent={"ok":True,"timed_out":True}))
                sessions.append(self)
            async def __aenter__(self):return self
            async def __aexit__(self,*args):pass
        @contextlib.asynccontextmanager
        async def streams(params):
            self.assertEqual(params.args[2],"--runtime")
            yield object(),object()
        sessions=[]
        with patch.object(check,"ClientSession",Session),patch.object(check,"stdio_client",streams):
            for tool,seconds,expected in (
                ("send_and_wait",120,130),("send_and_get_response",31,41),
                ("send_and_wait_for_completion",90,100),("wait_for_completion",60,70),
                ("wait_for_job",20,30),("get_status",None,30),
            ):
                args={} if seconds is None else {"timeout_seconds":seconds}
                result=await check.call(Path("/runtime"),"owner",tool,args,True)
                session=sessions[-1]
                self.assertEqual(session.initial,timedelta(seconds=30))
                session.initialize.assert_awaited_once()
                session.list_tools.assert_awaited_once()
                session.call_tool.assert_awaited_once_with(tool,args,read_timeout_seconds=timedelta(seconds=expected))
                self.assertTrue(result["timed_out"])

    def test_invalid_budget_cannot_extend_read_deadline(self):
        for value in (True,0,-1,121,1.5,"120",None):
            with self.subTest(value=value):
                self.assertEqual(check.tool_read_timeout("send_and_wait",{"timeout_seconds":value}),timedelta(seconds=30))
        self.assertEqual(check.tool_read_timeout("wait_for_job",{"timeout_seconds":120}),timedelta(seconds=30))


class CheckCLIRoutingTests(unittest.TestCase):
    def invoke(self,argv,reply=None):
        output=io.StringIO()
        with patch("sys.argv",["sb11-check","--runtime","/runtime","--actor","owner",*argv]),patch.object(check,"call",new_callable=AsyncMock,return_value=reply or {"ok":True,"gateway_connected":True}) as call,contextlib.redirect_stdout(output):
            code=check.main()
        return code,call,json.loads(output.getvalue())

    def test_every_existing_cli_command_routes_exact_arguments(self):
        cases=[
            ([], "get_status",{}),
            (["status","--conversation","c"],"get_status",{"conversation_id":"c"}),
            (["chats"],"list_chats",{}),
            (["repeat","--job-id","j","--count","50"],"set_repeat",{"job_id":"j","repeat_count":50}),
            (["edit","--job-id","j","--prompt","new","--count","2"],"update_job",{"job_id":"j","prompt":"new","repeat_count":2}),
            (["pause","--conversation","c"],"pause_queue",{"conversation_id":"c"}),
            (["resume","--conversation","c"],"resume_queue",{"conversation_id":"c"}),
            (["queue","--conversation","c"],"inspect_queue",{"conversation_id":"c"}),
            (["jobs","--limit","100","--conversation","c"],"list_jobs",{"limit":100,"conversation_id":"c"}),
            (["wait","--job-id","j","--seconds","20"],"wait_for_job",{"job_id":"j","timeout_seconds":20}),
            (["submit","--conversation","c","--request-id","r","--prompt","Tiếng Việt 😀"],"submit_prompt",{"conversation_id":"c","request_id":"r","prompt":"Tiếng Việt 😀"}),
            (["send-wait","--conversation","c","--request-id","r","--prompt","p","--seconds","120"],"send_and_wait",{"conversation_id":"c","request_id":"r","prompt":"p","timeout_seconds":120}),
            (["result","--job-id","j"],"get_result",{"job_id":"j"}),
            (["cancel","--job-id","j"],"cancel_job",{"job_id":"j"}),
        ]
        for argv,tool,args in cases:
            with self.subTest(tool=tool,argv=argv):
                code,call,result=self.invoke(argv)
                self.assertEqual(code,0)
                call.assert_awaited_once_with(Path("/runtime"),"owner",tool,args,True)
                self.assertTrue(result["ok"])

    def test_invalid_waits_rejected_before_opening_transport(self):
        for argv in (
            ["wait","--job-id","j","--seconds","21"],
            ["wait","--job-id","j","--seconds","0"],
            ["send-wait","--conversation","c","--request-id","r","--prompt","p","--seconds","121"],
        ):
            with self.subTest(argv=argv),patch("sys.argv",["sb11-check",*argv]),patch.object(check,"call",new_callable=AsyncMock) as call,contextlib.redirect_stderr(io.StringIO()),self.assertRaises(SystemExit) as exc:
                check.main()
            self.assertEqual(exc.exception.code,2)
            call.assert_not_awaited()

    def test_pending_delivery_is_not_cancelled_or_retried(self):
        reply={"ok":True,"job_id":"j","status":"queued","timed_out":True,"answer_available":False}
        code,call,result=self.invoke(["send-wait","--conversation","c","--request-id","r","--prompt","p"],reply)
        self.assertEqual(code,0)
        self.assertEqual(result,reply)
        self.assertEqual(call.await_count,1)
