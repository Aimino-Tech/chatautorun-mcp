"""Real MCP SDK wire-model tests, no running server or live browser."""
import json
import unittest
from mcp.types import Tool
from jsonschema import validate, ValidationError
from mcp_contract.adapter import Adapter, TOOLS
from mcp_contract.gateway import GatewayDomain
from mcp_contract import test_adapter as fixtures

class GatewayTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.bridge=fixtures.MockBrowserSkillBridge()
        self.queue=fixtures.MockQueue(self.bridge,fixtures.FakeClock())
        self.provider=fixtures.MockConversationProvider()
        self.adapter=Adapter(self.bridge,self.queue,self.provider)
        self.subject="owner"
        self.gateway=GatewayDomain(self.adapter,lambda:self.subject)

    async def test_exact_sdk_catalog_and_no_shadow(self):
        upstream=Tool(name="bsk_session",description="Existing",inputSchema={"type":"object"})
        tools=self.gateway.extend_catalog([upstream])
        self.assertEqual([t.name for t in tools],["bsk_session",*TOOLS])
        for t in tools[1:]:
            self.assertFalse(t.inputSchema["additionalProperties"])
            self.assertEqual(set(t.inputSchema["required"]),set(t.inputSchema["properties"]))
        with self.assertRaises(ValueError):self.gateway.extend_catalog(tools)
        with self.assertRaises(ValidationError):
            validate({"conversation_id":"chat-a","prompt":"text","request_id":"r","actor":"other"},tools[2].inputSchema)

    async def test_operator_denial_before_any_port_call(self):
        def denied():raise PermissionError("SECRET bearer token")
        self.gateway=GatewayDomain(self.adapter,denied)
        r=await self.gateway.dispatch("submit_prompt",{"conversation_id":"chat-a","prompt":"synthetic","request_id":"r"})
        self.assertTrue(r.isError)
        self.assertEqual(r.structuredContent,{"ok":False,"error":"OPERATOR_DENIED"})
        self.assertNotIn("SECRET",r.model_dump_json())
        self.assertEqual(self.queue.calls,0)

    async def test_real_mcp_result_and_subject_scope(self):
        r=await self.gateway.dispatch("submit_prompt",{"conversation_id":"chat-a","prompt":"synthetic","request_id":"r"})
        self.assertFalse(r.isError);self.assertEqual(json.loads(r.content[0].text),r.structuredContent)
        j=r.structuredContent["job_id"]
        self.subject="other"
        r=await self.gateway.dispatch("get_result",{"job_id":j})
        self.assertEqual(r.structuredContent["status"],"unknown")
        r=await self.gateway.dispatch("get_status",{"actor":"owner"})
        self.assertTrue(r.isError)
        self.assertEqual(r.structuredContent["error"],"INVALID_ARGUMENT")
