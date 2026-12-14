"""Actual legacy Unix-domain transport; never connects to a real user gateway."""
import asyncio
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

from mcp_contract.adapter import RequestConflict, RouteChanged
from mcp_contract.local.client import LocalRPC


@unittest.skipUnless(sys.platform == "linux", "Linux legacy Unix peer credentials")
class UnixTransportTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="mcp-unix-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / "gateway.sock"
        self.calls = []
        self.reply = b'{"ok":true,"value":"synthetic"}\n'
        self.server = await asyncio.start_unix_server(self.handle, path=str(self.path))
        self.path.chmod(0o600)
        self.addAsyncCleanup(self.close_server)
        self.rpc = LocalRPC(self.path, "owner")

    async def close_server(self):
        self.server.close()
        await self.server.wait_closed()

    async def handle(self, reader, writer):
        try:
            self.calls.append(json.loads(await reader.readline()))
            writer.write(self.reply)
            await writer.drain()
        finally:
            writer.close()
            await writer.wait_closed()

    async def test_real_socket_actor_and_unicode_request(self):
        result = await self.rpc.call("owner", "status", conversation_id="chat-1")
        self.assertEqual(result, {"ok": True, "value": "synthetic"})
        self.assertEqual(self.calls, [{"actor":"owner","command":{"op":"status","conversation_id":"chat-1"}}])
        await self.rpc.call("owner", "enqueue", prompt="Tiếng Việt 日本語 😀")
        self.assertEqual(self.calls[-1]["command"]["prompt"], "Tiếng Việt 日本語 😀")
        with self.assertRaises(PermissionError):
            await self.rpc.call("other", "status")
        self.assertEqual(len(self.calls), 2)

    async def test_unsafe_permissions_symlink_and_non_socket_rejected_before_connection(self):
        self.root.chmod(0o755)
        try:
            with self.assertRaises(PermissionError): await self.rpc.call("owner", "status")
        finally: self.root.chmod(0o700)
        self.path.chmod(0o644)
        try:
            with self.assertRaises(PermissionError): await self.rpc.call("owner", "status")
        finally: self.path.chmod(0o600)
        link = self.root / "link.sock"
        link.symlink_to(self.path)
        with self.assertRaises(PermissionError): await LocalRPC(link, "owner").call("owner", "status")
        regular = self.root / "regular"
        regular.write_text("not a socket")
        regular.chmod(0o600)
        with self.assertRaises(PermissionError): await LocalRPC(regular, "owner").call("owner", "status")
        self.assertEqual(self.calls, [])

    async def test_malformed_and_ambiguous_reply_does_not_poison_next_call(self):
        for raw in (b'{"ok":true}', b'not JSON\n', b'[]\n', b'{"ok":true,"ok":true}\n',
                    b'{"ok":false,"ok":true}\n'):
            with self.subTest(raw=raw):
                self.reply = raw
                with self.assertRaises(ValueError): await self.rpc.call("owner", "status")
        self.reply = b'{"ok":true,"recovered":true}\n'
        self.assertEqual(await self.rpc.call("owner","status"), {"ok":True,"recovered":True})

    async def test_exact_error_mapping_over_real_socket(self):
        for error, kind in (("REQUEST_ID_CONFLICT",RequestConflict),("ROUTE_UNAVAILABLE",RouteChanged),
                            ("UNKNOWN",RuntimeError)):
            self.reply = json.dumps({"ok":False,"error":error}).encode()+b"\n"
            with self.assertRaises(kind): await self.rpc.call("owner","status")
        self.reply=b'{"ok":false,"error":"TOO_LATE"}\n'
        self.assertEqual(await self.rpc.call("owner","cancel",job_id="j"),{"status":"too_late"})
        self.reply=b'{"ok":false,"error":"QUEUE_FULL"}\n'
        self.assertEqual(await self.rpc.call("owner","resume_queue",conversation_id="c"),{"ok":False,"error":"QUEUE_FULL"})
