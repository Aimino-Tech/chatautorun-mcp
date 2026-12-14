"""Actual loopback and Chrome framing boundaries, with isolated synthetic peers."""
import json
import queue
import socket
import struct
import threading
import unittest
from mcp_contract import test_native_recovery as recovery
from mcp_contract.local.portable import (config, exchange, exact, mac, recv_frame,
    send_frame, server_request, server_response, write_private)


class PortableBoundaries(unittest.TestCase):
    setUp = recovery.NativeRecoveryTests.setUp
    start = recovery.NativeRecoveryTests.start
    ready = recovery.NativeRecoveryTests.ready
    request = recovery.NativeRecoveryTests.request

    def test_ambiguous_config_and_endpoint_rejected_before_connection(self):
        path = self.runtime / "config.json"
        raw = path.read_bytes()
        write_private(path, raw.replace(b'"actor": "owner"', b'"actor": "other", "actor": "owner"'))
        with self.assertRaisesRegex(ValueError, "duplicate JSON"):
            config(self.runtime)
        write_private(path, raw)
        write_private(self.endpoint, b'{"port":1,"port":2}')
        with self.assertRaisesRegex(ValueError, "duplicate JSON"):
            exchange(self.runtime, "owner", {"op":"status"})
        write_private(self.endpoint, b'[]')
        with self.assertRaisesRegex(ValueError, "invalid endpoint"):
            exchange(self.runtime, "owner", {"op":"status"})

    def test_native_duplicate_reply_never_becomes_success(self):
        self.process, frames = self.start()
        self.ready(frames)
        reply = self.request({"op":"status"})
        cmd = frames.get(timeout=8)
        raw = ('{"id":"'+cmd["id"]+'","result":{"ok":false,"ok":true}}').encode()
        self.process.stdin.write(struct.pack("=I",len(raw))+raw)
        self.process.stdin.flush()
        self.assertIsInstance(reply.get(timeout=9), Exception)
        self.process.wait(timeout=8)
        self.assertFalse(self.endpoint.exists())
        self.process, fresh = self.start()
        self.ready(fresh)

    def test_authenticated_reply_validation_and_recovery(self):
        _, key = config(self.runtime)
        cases = [
            ("bad_host", b'{}', PermissionError),
            ("bad_mac", b'{"ok":true}', PermissionError),
            ("signed", b'{"ok":false,"ok":true}', ValueError),
            ("signed", b'[]', ValueError),
            ("signed", b'{"ok":true,"status":"idle"}', None),
        ]
        for mode, body, error in cases:
            with self.subTest(mode=mode,body=body):
                with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as listener:
                    listener.bind(("127.0.0.1",0))
                    listener.listen(1)
                    listener.settimeout(4)
                    write_private(self.endpoint,json.dumps({"port":listener.getsockname()[1]}).encode())
                    outcome=queue.Queue()
                    def peer():
                        try:
                            conn,_=listener.accept()
                            with conn:
                                conn.settimeout(4)
                                if mode=="bad_host":
                                    exact(conn,32)
                                    conn.sendall(b"x"*64)
                                    self.assertEqual(conn.recv(1),b"")
                                else:
                                    raw,nonce=server_request(conn,key)
                                    self.assertEqual(json.loads(raw),{"actor":"owner","command":{"op":"status"}})
                                    if mode=="bad_mac":
                                        send_frame(conn,b"x"*32+body)
                                    else:
                                        server_response(conn,key,nonce,body)
                            outcome.put(None)
                        except BaseException as exc:
                            outcome.put(exc)
                    t=threading.Thread(target=peer,daemon=True)
                    t.start()
                    try:
                        if error:
                            with self.assertRaises(error):
                                exchange(self.runtime,"owner",{"op":"status"})
                        else:
                            self.assertEqual(exchange(self.runtime,"owner",{"op":"status"}),{"ok":True,"status":"idle"})
                    finally:
                        t.join(timeout=5)
                    self.assertFalse(t.is_alive())
                    exc=outcome.get(timeout=1)
                    if exc is not None:raise exc
