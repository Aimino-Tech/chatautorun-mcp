"""Fast MCP boundary twin: real SDK stdio and native host, synthetic browser peer.

This does not qualify the actual Chrome extension. It tests SDK validation and
multiplexed reply correlation across the real transport without a private repo.
"""
import asyncio
from datetime import timedelta
import sys
import unittest

from jsonschema import validate
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp_contract.local.suite import TOOLS_LOCAL
from mcp_contract import test_native_recovery as recovery
from mcp_contract.test_portable import write_frame


class StdioNativeTwinTests(unittest.IsolatedAsyncioTestCase):
    setUp = recovery.NativeRecoveryTests.setUp
    start = recovery.NativeRecoveryTests.start
    request = recovery.NativeRecoveryTests.request
    ready = recovery.NativeRecoveryTests.ready

    def start_ready(self):
        self.process, frames = self.start()
        self.ready(frames)
        params = StdioServerParameters(command=sys.executable, args=[
            '-m', 'mcp_contract.local.server', '--runtime', str(self.runtime),
            '--actor', 'owner'])
        return params, frames

    async def test_sdk_catalog_and_invalid_calls_never_reach_native_peer(self):
        params, frames = self.start_ready()
        async with stdio_client(params) as (read, write), ClientSession(
                read, write, read_timeout_seconds=timedelta(seconds=5)) as client:
            await client.initialize()
            tools = (await client.list_tools()).tools
            self.assertEqual(len(tools), len(TOOLS_LOCAL))
            self.assertEqual({t.name for t in tools}, TOOLS_LOCAL)
            sample = {"conversation_id": "qa-chat", "job_id": "qa-job",
                      "request_id": "qa-request", "prompt": "qa synthetic prompt",
                      "timeout_seconds": 1, "repeat_count": 1, "limit": 1,
                      "items": [{"request_id": "qa-request", "prompt": "qa prompt"}]}
            for tool in tools:
                with self.subTest(tool=tool.name):
                    # Even a client attempting to override its launch identity
                    # must be rejected before reaching the browser transport.
                    arguments = {key: sample[key] for key in tool.inputSchema.get('required', [])}
                    if tool.name == 'update_job':
                        arguments['prompt'] = sample['prompt']
                    # Confirm the unmodified request really is valid. The
                    # identity override is the only intentional schema error.
                    validate(arguments, tool.inputSchema)
                    result = await client.call_tool(tool.name, {**arguments, 'actor': 'other'})
                    self.assertTrue(result.isError, result)
            result = await client.call_tool('nonexistent_qa_tool', {})
            self.assertTrue(result.isError, result)
            self.assertTrue(frames.empty(), 'invalid SDK calls reached native peer')
            valid = asyncio.create_task(client.call_tool('list_chats', {}))
            try:
                frame = await asyncio.to_thread(frames.get, True, 5)
                self.assertEqual(frame['command'], {'op': 'list_chats'})
                value = {'ok': True, 'chats': [{'conversation_id': 'qa-chat', 'title': 'Grüße 世界'}]}
                write_frame(self.process.stdin, {'id': frame['id'], 'result': value})
                answer = await valid
                self.assertFalse(answer.isError, answer)
                self.assertEqual(answer.structuredContent, value)
                self.assertTrue(frames.empty())
            finally:
                if not valid.done():
                    valid.cancel()
                    await asyncio.gather(valid, return_exceptions=True)

    async def test_concurrent_sdk_calls_reject_wrong_chat_without_poisoning_other_call(self):
        params, frames = self.start_ready()
        async with stdio_client(params) as (read, write), ClientSession(
                read, write, read_timeout_seconds=timedelta(seconds=10)) as client:
            await client.initialize()
            targets = ('chat-a', 'chat-b')
            tasks = {target: asyncio.create_task(client.call_tool('inspect_queue',
                     {'conversation_id': target})) for target in targets}
            seen = set()
            try:
                for _ in targets:
                    frame = await asyncio.to_thread(frames.get, True, 5)
                    command = frame['command']
                    target = command['conversation_id']
                    self.assertIn(target, targets)
                    self.assertNotIn(target, seen)
                    self.assertEqual(command, {'op': 'inspect_queue', 'conversation_id': target})
                    seen.add(target)
                    # A plausible result for the wrong conversation must not
                    # be surfaced as the result of the original request.
                    result = {'ok': True, 'conversation_id': 'wrong-chat' if target == 'chat-a' else target,
                              'count': 1 if target == 'chat-a' else 0, 'items': []}
                    write_frame(self.process.stdin, {'id': frame['id'], 'result': result})
                self.assertEqual(seen, set(targets))
                bad, good = await asyncio.gather(*(tasks[t] for t in targets))
                self.assertTrue(bad.isError, bad)
                self.assertEqual(bad.structuredContent['error'], 'UNCERTAIN')
                self.assertNotIn('items', bad.structuredContent)
                self.assertFalse(good.isError, good)
                self.assertEqual(good.structuredContent,
                                 {'ok': True, 'conversation_id': 'chat-b', 'count': 0, 'items': []})
                self.assertTrue(frames.empty())
            finally:
                for task in tasks.values():
                    if not task.done(): task.cancel()
                await asyncio.gather(*tasks.values(), return_exceptions=True)
