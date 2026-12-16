import unittest
from types import SimpleNamespace
from mcp_contract.local import providers, suite
from mcp_contract.gateway import _response

class FakeQueue:
    def __init__(self, binding=None): self.binding=binding
    async def get(self, actor, job_id):
        if self.binding is None: return None
        return SimpleNamespace(binding=SimpleNamespace(conversation_id=self.binding))

class FakeBridge:
    def __init__(self, chats): self.chats=chats
    async def list_chats(self, actor): return {"ok":True,"chats":self.chats}

class ProviderContractTests(unittest.IsolatedAsyncioTestCase):
    async def test_same_submit_contract_routes_all_four_providers(self):
        targets={"chatgpt":"chat-123","muse":"muse|conversation-123","dots":"dots|user~thread","gemini":"gemini|conversation-123"}
        for provider,conversation in targets.items():
            calls=[]
            async def invoke(name,args):
                calls.append((name,args))
                return _response({"ok":True,"job_id":"job-1","status":"queued","conversation_id":conversation})
            result=await providers.execute(None,"actor","submit_prompt",{"provider":provider,"conversation_id":conversation,"request_id":"r1","prompt":"test"},invoke)
            self.assertTrue(result.structuredContent["ok"],provider)
            self.assertEqual(result.structuredContent["provider"],provider)
            self.assertEqual(calls,[('submit_prompt',{"conversation_id":conversation,"request_id":"r1","prompt":"test"})])

    async def test_explicit_provider_mismatch_is_rejected_before_dispatch(self):
        calls=[]
        async def invoke(name,args): calls.append(name); return _response({"ok":True})
        result=await providers.execute(None,"actor","submit_prompt",{"provider":"muse","conversation_id":"chat-123","request_id":"r1","prompt":"test"},invoke)
        self.assertEqual(result.structuredContent["error"],"PROVIDER_MISMATCH")
        self.assertEqual(calls,[])

    async def test_job_provider_is_derived_from_immutable_binding(self):
        for provider,conversation in (("muse","muse|c1"),("dots","dots|u~t"),("gemini","gemini|c1"),("chatgpt","chat-1")):
            adapter=SimpleNamespace(queue=FakeQueue(conversation))
            async def invoke(name,args): return _response({"ok":True,"job_id":"job-1","status":"completed"})
            result=await providers.execute(adapter,"actor","get_result",{"job_id":"job-1","provider":provider},invoke)
            self.assertTrue(result.structuredContent["ok"],provider)
            self.assertEqual(result.structuredContent["provider"],provider)

    async def test_job_provider_cannot_be_overridden_by_caller(self):
        adapter=SimpleNamespace(queue=FakeQueue("muse|c1"))
        async def invoke(name,args): raise AssertionError("must not dispatch")
        result=await providers.execute(adapter,"actor","get_result",{"job_id":"job-1","provider":"gemini"},invoke)
        self.assertEqual(result.structuredContent["error"],"PROVIDER_MISMATCH")

    async def test_list_chats_filters_and_labels_exact_provider_targets(self):
        chats=[{"conversation_id":"chat-1"},{"conversation_id":"muse|c1"},{"conversation_id":"dots|u~t"},{"conversation_id":"gemini|c1"}]
        adapter=SimpleNamespace(bridge=FakeBridge(chats))
        async def invoke(name,args): return _response({"ok":True,"chats":chats})
        for provider in providers.PROVIDERS:
            result=await providers.execute(adapter,"actor","list_chats",{"provider":provider},invoke)
            self.assertEqual(len(result.structuredContent["chats"]),1)
            self.assertEqual(result.structuredContent["chats"][0]["provider"],provider)
        result=await providers.execute(adapter,"actor","list_chats",{"provider":"all"},invoke)
        self.assertEqual(len(result.structuredContent["chats"]),4)

    async def test_list_chats_can_filter_to_one_exact_test_conversation(self):
        chats=[{"conversation_id":"chat-1"},{"conversation_id":"muse|c1"},{"conversation_id":"dots|u~t"},{"conversation_id":"gemini|c1"}]
        adapter=SimpleNamespace(bridge=FakeBridge(chats))
        async def invoke(name,args): return _response({"ok":True,"chats":chats})
        result=await providers.execute(adapter,"actor","list_chats",{"provider":"muse","conversation_id":"muse|c1"},invoke)
        self.assertEqual(result.structuredContent["provider"],"muse")
        self.assertEqual([c["conversation_id"] for c in result.structuredContent["chats"]],["muse|c1"])

    async def test_list_chats_rejects_provider_mismatch_before_listing(self):
        calls=[]
        async def invoke(name,args): calls.append(name); return _response({"ok":True,"chats":[]})
        result=await providers.execute(None,"actor","list_chats",{"provider":"gemini","conversation_id":"muse|c1"},invoke)
        self.assertEqual(result.structuredContent["error"],"PROVIDER_MISMATCH")
        self.assertEqual(calls,[])

    def test_live_tool_schemas_advertise_all_providers_and_exact_chat_filter(self):
        tools={t.name:t for t in providers.schemas(suite.catalog())}
        expected=["chatgpt","muse","dots","gemini"]
        for name, tool in tools.items():
            enum=tool.inputSchema["properties"]["provider"]["enum"]
            self.assertEqual(enum,expected+(["all"] if name=="list_chats" else []),name)
            self.assertIn("provider",tool.description.lower(),name)
        listing=tools["list_chats"]
        self.assertIn("conversation_id",listing.inputSchema["properties"])
        self.assertNotIn("conversation_id", listing.inputSchema.get("required", []))
        self.assertIn("provider=all",listing.description)

    async def test_provider_identity_parser_is_exact(self):
        self.assertEqual([providers.provider_of(x) for x in ("chat-1","muse|c1","dots|u~t","gemini|c1")],list(providers.PROVIDERS))
        self.assertIsNone(providers.provider_of("unknown|c1"))
