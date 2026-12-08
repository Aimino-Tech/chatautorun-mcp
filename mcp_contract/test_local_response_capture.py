import asyncio
import json
import unittest
from dataclasses import replace
from hashlib import sha256

from mcp_contract.adapter import Adapter, Binding, Job, ProviderResult
from mcp_contract.local.client import LocalBridge, LocalQueue, LocalResponseSource
from mcp_contract.local.provider_sdk import ResponseProvider, ResponseRequest
from mcp_contract.local.protocol import checked_request
from mcp_contract.local.suite import execute


BINDING = Binding("session-1", "1", "conversation-1", "document-1")
ANSWER = "SB11_RESPONSE_OK_2026"
ANSWER_DIGEST = sha256(ANSWER.encode()).hexdigest()


class FakeRPC:
    def __init__(self, response=None, job=None):
        self.response = response
        self.job = job
        self.calls = []

    async def call(self, actor, op, **fields):
        self.calls.append((actor, op, fields))
        if op == "response":
            return self.response
        if op == "complete_response":
            return {"ok": True, "job": self.job}
        if op == "status":
            return {"ok": True, "binding": {
                "session_id": BINDING.session_id, "tab_id": BINDING.tab_id,
                "conversation_id": BINDING.conversation_id, "document_id": BINDING.document_id},
                "response_capture_available": True, "response_capture_mode": "rendered_dom"}
        raise AssertionError(op)


class FakeBridge:
    async def status(self, actor):
        return {"connected": True, "provider_connected": False,
                "response_capture_available": True, "response_capture_mode": "rendered_dom"}

    async def selected(self, actor):
        return BINDING

    async def current(self, actor, binding):
        return binding == BINDING


class FakeQueue:
    def __init__(self, job):
        self.job = job
        self.completed = 0

    async def get(self, actor, job_id):
        return self.job if self.job and self.job.job_id == job_id else None

    async def complete_if_current(self, actor, expected, assistant_id, answer_digest):
        self.completed += 1
        self.job = replace(expected, revision=expected.revision + 1, status="completed",
                           assistant_message_id=assistant_id, answer_digest=answer_digest)
        return self.job


class FakeProvider:
    def __init__(self, result):
        self.value = result
        self.calls = 0

    async def result(self, actor, binding, user_message_id):
        self.calls += 1
        return self.value


def make_job(*, user_message_id="user-message-1", status="awaiting_result"):
    return Job(job_id="mcp-" + "a" * 64, binding=BINDING, digest="b" * 64,
               status=status, user_message_id=user_message_id, actor="local-owner",
               request_id="response-test", revision=4)


def make_event():
    return {"event": "response.captured", "event_id": "event-1", "actor": "local-owner",
            "job_id": "mcp-" + "a" * 64, "request_id": "response-test",
            "conversation_id": BINDING.conversation_id,
            "binding": {"session_id": BINDING.session_id, "tab_id": BINDING.tab_id,
                        "conversation_id": BINDING.conversation_id, "document_id": BINDING.document_id},
            "user_message_id": "user-message-1", "assistant_message_id": "assistant-message-1",
            "answer": ANSWER, "answer_digest": ANSWER_DIGEST, "source": "extension_dom",
            "capture_method": "visible_dom", "verified_provider_response": False}


class LocalResponseCaptureTests(unittest.IsolatedAsyncioTestCase):
    async def test_status_separates_api_provider_from_dom_response_capture(self):
        rpc = FakeRPC()
        status = await LocalBridge(rpc).status("local-owner")
        self.assertTrue(status["connected"])
        self.assertFalse(status["provider_connected"])
        self.assertTrue(status["response_capture_available"])
        self.assertEqual(status["response_capture_mode"], "rendered_dom")

    async def test_local_source_returns_exact_correlated_rendered_answer(self):
        event = make_event()
        rpc = FakeRPC({"ok": True, "status": "completed", "event": event})
        source = LocalResponseSource(rpc)
        result = await source.read(ResponseRequest("local-owner", BINDING, "user-message-1"))
        self.assertEqual(result.status, "completed")
        self.assertEqual(result.answer, ANSWER)
        self.assertEqual(result.source, "extension_dom")
        self.assertFalse(result.verified_provider_response)
        self.assertEqual(result.capture_method, "visible_dom")
        self.assertEqual(rpc.calls[0][1], "response")

    async def test_local_source_rejects_wrong_binding_or_tampered_digest(self):
        event = make_event()
        event["binding"]["document_id"] = "other-document"
        rpc = FakeRPC({"ok": True, "status": "completed", "event": event})
        result = await LocalResponseSource(rpc).read(ResponseRequest("local-owner", BINDING, "user-message-1"))
        self.assertEqual(result.status, "ambiguous")
        event = make_event()
        event["answer"] = "tampered"
        rpc = FakeRPC({"ok": True, "status": "completed", "event": event})
        result = await LocalResponseSource(rpc).read(ResponseRequest("local-owner", BINDING, "user-message-1"))
        self.assertEqual(result.status, "ambiguous")

    async def test_adapter_returns_rendered_answer_and_persists_completion_receipt(self):
        job = make_job()
        queue = FakeQueue(job)
        provider = FakeProvider(ProviderResult(
            "completed", BINDING.conversation_id, job.user_message_id,
            "assistant-message-1", ANSWER, BINDING, True,
            source="extension_dom", verified_provider_response=False, capture_method="visible_dom"))
        adapter = Adapter(FakeBridge(), queue, provider)
        result = await adapter.get_result("local-owner", job.job_id)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["answer"], ANSWER)
        self.assertEqual(result["source"], "extension_dom")
        self.assertFalse(result["verified_provider_response"])
        self.assertEqual(result["capture_method"], "visible_dom")
        self.assertEqual(queue.completed, 1)

    async def test_acknowledged_send_without_user_id_remains_pollable(self):
        job = make_job(user_message_id=None)
        queue = FakeQueue(job)
        provider = FakeProvider(ProviderResult("pending"))
        adapter = Adapter(FakeBridge(), queue, provider)
        result = await adapter.get_result("local-owner", job.job_id)
        self.assertEqual(result["status"], "awaiting_result")
        self.assertEqual(result["provider_status"], "pending")
        self.assertEqual(provider.calls, 0)

    async def test_complete_response_rpc_returns_persisted_job(self):
        expected = make_job()
        updated = replace(expected, revision=5, status="completed",
                          assistant_message_id="assistant-message-1", answer_digest=ANSWER_DIGEST)
        rpc = FakeRPC(job={"job_id": updated.job_id, "binding": {
            "session_id": BINDING.session_id, "tab_id": BINDING.tab_id,
            "conversation_id": BINDING.conversation_id, "document_id": BINDING.document_id},
            "digest": updated.digest, "status": updated.status, "actor": updated.actor,
            "request_id": updated.request_id, "revision": updated.revision,
            "user_message_id": updated.user_message_id, "assistant_message_id": updated.assistant_message_id,
            "answer_digest": updated.answer_digest})
        job = await LocalQueue(rpc).complete_if_current(
            "local-owner", expected, "assistant-message-1", ANSWER_DIGEST)
        self.assertEqual(job.status, "completed")
        self.assertEqual(job.answer_digest, ANSWER_DIGEST)
        self.assertEqual(rpc.calls[0][1], "complete_response")

    async def test_protocol_accepts_bound_response_operations_only(self):
        binding = {"session_id": "session-1", "tab_id": "1",
                   "conversation_id": "conversation-1", "document_id": "document-1"}
        response = {"actor": "local-owner", "command": {
            "op": "response", "expected_binding": binding, "user_message_id": "user-message-1"}}
        self.assertEqual(checked_request(json.dumps(response), "local-owner")["op"], "response")
        complete = {"actor": "local-owner", "command": {
            "op": "complete_response", "expected_binding": binding, "job_id": "mcp-" + "a" * 64,
            "user_message_id": "user-message-1", "assistant_message_id": "assistant-message-1",
            "answer_digest": ANSWER_DIGEST}}
        self.assertEqual(checked_request(json.dumps(complete), "local-owner")["op"], "complete_response")
        del response["command"]["expected_binding"]
        with self.assertRaises(ValueError):
            checked_request(json.dumps(response), "local-owner")

    async def test_strict_send_and_get_response_accepts_dom_capture_not_api_provider(self):
        class FakeSuite:
            def __init__(self):
                self.calls = []
            async def call(self, actor, name, args):
                self.calls.append((name, args))
                if name == "get_status":
                    return {"ok": True, "gateway_connected": True,
                            "conversation_id": BINDING.conversation_id,
                            "provider_connected": False, "response_capture_available": True}
                if name == "submit_prompt":
                    return {"ok": True, "job_id": "mcp-" + "a" * 64, "status": "awaiting_result"}
                if name == "get_result":
                    return {"ok": True, "status": "completed", "conversation_id": BINDING.conversation_id,
                            "answer": ANSWER, "source": "extension_dom",
                            "verified_provider_response": False, "capture_method": "visible_dom"}
                raise AssertionError(name)
        fake = FakeSuite()
        result = (await execute(fake, "local-owner", "send_and_get_response", {
            "conversation_id": BINDING.conversation_id, "prompt": "Return the marker.",
            "request_id": "response-test", "timeout_seconds": 5
        })).structuredContent
        self.assertTrue(result["answer_available"])
        self.assertEqual(result["answer"], ANSWER)
        self.assertEqual(result["source"], "extension_dom")
        self.assertFalse(result["verified_provider_response"])
        self.assertEqual(sum(name == "submit_prompt" for name, _ in fake.calls), 1)


if __name__ == "__main__":
    unittest.main()
