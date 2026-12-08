"""Actual MCP protocol round trips over the SDK's in-memory test transport.
The queue, provider and browser binding are fixtures; no live acceptance.
"""
import unittest
from datetime import timedelta
from mcp.server.fastmcp import FastMCP
from mcp.shared.memory import create_connected_server_and_client_session
from mcp_contract.adapter import Adapter, TOOLS, ProviderResult
from mcp_contract.gateway import mount_existing_gateway
from mcp_contract.test_adapter import MockBrowserSkillBridge, MockQueue, FakeClock, MockConversationProvider

class MountedGatewayTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.bridge=MockBrowserSkillBridge()
        self.queue=MockQueue(self.bridge,FakeClock())
        self.provider=MockConversationProvider()
        self.adapter=Adapter(self.bridge,self.queue,self.provider)
        self.gateway=FastMCP("isolated-test-only")
        self.subject="owner"
        self.allowed=True

        @self.gateway.tool()
        async def existing_ping() -> str:
            return "preserved"

        def require():
            if not self.allowed:
                raise PermissionError("private details")

        self.require=require
        mount_existing_gateway(self.gateway,self.adapter,require_operator=self.require,
                               verified_subject=lambda:self.subject)

    async def test_protocol_round_trip_four_tools_and_existing_tool(self):
        async with create_connected_server_and_client_session(
                self.gateway,read_timeout_seconds=timedelta(seconds=10)) as client:
            self.assertEqual({t.name for t in (await client.list_tools()).tools},
                             {"existing_ping",*TOOLS})
            self.assertEqual((await client.call_tool("existing_ping",{})).content[0].text,"preserved")
            status=(await client.call_tool("get_status",{})).structuredContent
            self.assertEqual(status["conversation_id"],"chat-a")
            args={"conversation_id":"chat-a","request_id":"wire-1","prompt":"synthetic"}
            submit=await client.call_tool("submit_prompt",args)
            j=submit.structuredContent["job_id"]
            self.assertEqual((await client.call_tool("submit_prompt",args)).structuredContent["job_id"],j)
            self.assertEqual(self.queue.calls,1)
            self.queue.move(j,"awaiting_result","user-1")
            self.provider.value=ProviderResult("completed","chat-a","user-1","assistant-1",
                                               "synthetic answer",self.bridge.choice,True)
            result=await client.call_tool("get_result",{"job_id":j})
            self.assertEqual(result.structuredContent["answer"],"synthetic answer")
            cancel=await client.call_tool("cancel_job",{"job_id":j})
            self.assertEqual(cancel.structuredContent["status"],"too_late")
            second=await client.call_tool("submit_prompt",{**args,"request_id":"wire-2"})
            cancelled=await client.call_tool("cancel_job",{"job_id":second.structuredContent["job_id"]})
            self.assertEqual(cancelled.structuredContent["status"],"cancelled")

    async def test_revocation_and_bad_arguments(self):
        async with create_connected_server_and_client_session(self.gateway) as client:
            self.allowed=False
            r=await client.call_tool("submit_prompt",{"conversation_id":"chat-a","request_id":"r","prompt":"x"})
            self.assertTrue(r.isError)
            self.assertEqual(r.structuredContent["error"],"OPERATOR_DENIED")
            self.assertNotIn("private details",r.model_dump_json())
            self.assertEqual(self.queue.calls,0)
            self.allowed=True
            r=await client.call_tool("get_status",{"actor":"owner"})
            self.assertTrue(r.isError)
            self.assertEqual(r.structuredContent["error"],"INVALID_ARGUMENT")
            self.subject=""
            self.assertEqual((await client.call_tool("get_status",{})).structuredContent["error"],"OPERATOR_DENIED")

    async def test_collision_and_double_mount_fail_closed(self):
        with self.assertRaises(ValueError):
            mount_existing_gateway(self.gateway,self.adapter,require_operator=self.require,
                                   verified_subject=lambda:self.subject)
        @self.gateway.tool(name="get_status")
        async def colliding_tool() -> str:
            return "wrong tool"
        async with create_connected_server_and_client_session(self.gateway) as client:
            r=await client.call_tool("get_status",{})
            self.assertTrue(r.isError)
            self.assertEqual(r.structuredContent["error"],"DOMAIN_CATALOG_UNAVAILABLE")
