"""Process-level native transport recovery; no mock of the host or socket."""
import json
import os
from pathlib import Path
import queue
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest

from mcp_contract.local.portable import init_runtime, write_private, exchange
from mcp_contract.test_portable import read_frame, write_frame, ORIGIN


class NativeRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.runtime = Path(self.temp.name) / "runtime"
        init_runtime(self.runtime)
        self.endpoint = self.runtime / "endpoint.json"
        write_private(self.runtime / "config.json", json.dumps({
            "actor": "owner", "origin": ORIGIN, "key": os.urandom(32).hex()
        }).encode())

    def start(self):
        p = subprocess.Popen([sys.executable, "-m", "mcp_contract.local.portable_host",
                              "--runtime", str(self.runtime), ORIGIN],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        frames = queue.Queue()
        def read():
            try:
                while True:
                    frames.put(read_frame(p.stdout))
            except (EOFError, OSError):
                pass
        t = threading.Thread(target=read, daemon=True)
        t.start()
        def cleanup():
            if p.poll() is None:
                p.kill()
                p.wait(timeout=5)
            t.join(timeout=3)
            for stream in (p.stdin, p.stdout, p.stderr):
                stream.close()
        self.addCleanup(cleanup)
        self.assertEqual(frames.get(timeout=8)["type"], "hello")
        self.assertFalse(self.endpoint.exists(), "stale endpoint must be gone before hello")
        write_frame(p.stdin, {"type": "ready"})
        # Readiness is an actual
        # authenticated RPC, not merely file existence.
        return p, frames

    def request(self, command):
        result = queue.Queue()
        def run():
            try:
                result.put(exchange(self.runtime, "owner", command))
            except Exception as e:
                result.put(e)
        t = threading.Thread(target=run, daemon=True)
        t.start()
        self.addCleanup(t.join, 10)
        return result

    def ready(self, frames):
        until = time.monotonic() + 8
        while time.monotonic() < until:
            reply = self.request({"op": "status"})
            # A stale endpoint may refuse immediately; do not retry an
            # outstanding call. Wait for either its exception or a native frame.
            while True:
                try:
                    cmd = frames.get(timeout=.05)
                except queue.Empty:
                    try:
                        value = reply.get_nowait()
                    except queue.Empty:
                        if time.monotonic() < until:
                            continue
                        self.fail("readiness RPC timed out")
                    self.assertIsInstance(value, Exception)
                    break
                write_frame(self.process.stdin, {"id": cmd["id"], "result": {"ok": True, "status": "idle"}})
                self.assertEqual(reply.get(timeout=9), {"ok": True, "status": "idle"})
                return
        code=self.process.poll()
        diagnostic=self.process.stderr.read().decode(errors="replace") if code is not None else "process still running"
        self.fail(f"native host failed to become ready: exit={code}; {diagnostic}")

    def test_kill_during_rpc_then_restart_replaces_stale_endpoint(self):
        self.process, frames = self.start()
        self.ready(frames)
        reply = self.request({"op": "status"})
        interrupted = frames.get(timeout=8)
        self.process.kill()
        self.process.wait(timeout=5)
        self.assertIsInstance(reply.get(timeout=9), Exception)
        # No successful receipt can be invented after a lost connection.
        with self.assertRaises((OSError, EOFError, ValueError)):
            exchange(self.runtime, "owner", {"op": "status"})
        self.assertTrue(self.endpoint.exists(), "crash left a stale endpoint for recovery")
        self.process, fresh = self.start()
        self.ready(fresh)
        reply = self.request({"op": "status"})
        cmd = fresh.get(timeout=8)
        self.assertNotEqual(cmd["id"], interrupted["id"])
        write_frame(self.process.stdin, {"id": cmd["id"], "result": {"ok": True, "status": "recovered"}})
        self.assertEqual(reply.get(timeout=9), {"ok": True, "status": "recovered"})

    def test_mismatched_response_fails_closed_and_releases_lock(self):
        self.process, frames = self.start()
        self.ready(frames)
        reply = self.request({"op": "status"})
        cmd = frames.get(timeout=8)
        write_frame(self.process.stdin, {"id": cmd["id"] + "-wrong", "result": {"ok": True}})
        self.assertIsInstance(reply.get(timeout=9), Exception)
        self.assertNotEqual(self.process.wait(timeout=8), 0)
        self.assertFalse(self.endpoint.exists())
        self.process, fresh = self.start()
        self.ready(fresh)

    def test_malformed_native_frame_terminates_session(self):
        self.process, frames = self.start()
        self.ready(frames)
        self.process.stdin.write(struct.pack("=I", 0))
        self.process.stdin.flush()
        self.process.wait(timeout=8)
        self.assertFalse(self.endpoint.exists())
        with self.assertRaises((OSError, EOFError, ValueError)):
            exchange(self.runtime, "owner", {"op": "status"})
        self.process, fresh = self.start()
        self.ready(fresh)
