"""Authenticated native protocol integration and deterministic schema boundaries."""
import json
import os
import socket
import unittest
from mcp_contract.local.protocol import checked_request, FIELDS
from mcp_contract.local.portable import config, exact, mac, send_frame, recv_frame
from mcp_contract import test_native_recovery as recovery
from mcp_contract.test_portable import write_frame


class ProtocolSchemaTests(unittest.TestCase):
    def test_every_native_operation_rejects_extra_fields_and_missing_required_fields(self):
        binding={"session_id":"s","tab_id":"1","conversation_id":"c","document_id":"d"}
        for op,fields in FIELDS.items():
            required={field:"value" for field in fields}
            command={"op":op,**required}
            if op in ("enqueue","list","shared_result","completion","response","complete_response"):
                command["expected_binding"]=binding
            if op=="update_job":command["prompt"]="new prompt"
            def parse(c):return checked_request(json.dumps({"actor":"owner","command":c}),"owner")
            with self.subTest(op=op):
                self.assertEqual(parse(command),command)
                with self.assertRaises(ValueError):parse({**command,"unexpected":True})
                for field in fields:
                    with self.assertRaises(ValueError):parse({k:v for k,v in command.items() if k!=field})
                if "expected_binding" in command:
                    with self.assertRaises(ValueError):parse({k:v for k,v in command.items() if k!="expected_binding"})


# Reuse only the process fixture, not inherited test methods.
class NativeProtocolTests(unittest.TestCase):
    setUp=recovery.NativeRecoveryTests.setUp
    start=recovery.NativeRecoveryTests.start
    request=recovery.NativeRecoveryTests.request
    ready=recovery.NativeRecoveryTests.ready

    def start_ready(self):
        self.process,frames=self.start()
        self.ready(frames)
        return frames

    def wire(self,raw,*,replay=None):
        key=config(self.runtime)[1]
        port=json.loads(self.endpoint.read_text())["port"]
        with socket.create_connection(("127.0.0.1",port),timeout=2) as sock:
            client=os.urandom(32)
            sock.sendall(client)
            proof=exact(sock,64)
            nonce=client+proof[:32]
            self.assertEqual(proof[32:],mac(key,b"host",nonce))
            packet=mac(key,b"request",nonce,raw)+raw
            send_frame(sock,replay if replay is not None else packet)
            if replay is not None:
                self.assertEqual(sock.recv(1),b"")
                return None
            answer=recv_frame(sock)
            self.assertEqual(answer[:32],mac(key,b"response",nonce,answer[32:]))
            return packet,json.loads(answer[32:])

    def test_invalid_authenticated_commands_and_replay_never_reach_native_peer(self):
        frames=self.start_ready()
        raw=b'{"actor":"owner","command":{"op":"not_a_tool"}}'
        packet,answer=self.wire(raw)
        self.assertEqual(answer,{"ok":False,"error":"INVALID_REQUEST"})
        self.wire(raw,replay=packet)
        for command in ({"op":[]},{"op":"status","unexpected":True},{"op":"update_job","job_id":"j"}):
            _,answer=self.wire(json.dumps({"actor":"owner","command":command}).encode())
            self.assertEqual(answer,{"ok":False,"error":"INVALID_REQUEST"})
        for raw in (
            b'{"actor":"owner","command":{"op":"list_chats","op":"status"}}',
            b'{"actor":"other","actor":"owner","command":{"op":"status"}}',
            b'{"actor":"owner","command":{"op":"shared_result","job_id":"job","expected_binding":null}}',
            b'{"actor":"owner","command":{"op":"status","expected_binding":{"document_id":"a","document_id":"b"}}}',
        ):
            _,answer=self.wire(raw)
            self.assertEqual(answer,{"ok":False,"error":"INVALID_REQUEST"})
        self.assertTrue(frames.empty())
        # A bad request does not poison subsequent valid authenticated RPCs.
        self.ready(frames)

    def test_shared_response_requires_exact_event_and_receipt(self):
        frames=self.start_ready()
        event={"event":"response.shared","event_id":"ev","job_id":"job","request_id":"req",
               "conversation_id":"chat","answer":"Explicitly shared answer","source":"user_shared",
               "verified_provider_response":False}
        receipt={k:event[k] for k in ("event_id","job_id","request_id","conversation_id")}
        command={"op":"shared_result","job_id":"job","expected_binding":{"conversation_id":"chat"}}
        def fetch(extra):
            reply=self.request(command)
            native=frames.get(timeout=8)
            self.assertEqual(native["command"],command)
            write_frame(self.process.stdin,{"id":native["id"],"result":{"ok":True,"status":"shared",**receipt,**extra}})
            return reply.get(timeout=9)
        self.assertEqual(fetch({}),{"ok":False,"error":"SHARED_EVENT_UNCONFIRMED"})
        write_frame(self.process.stdin,{"type":"response.shared","value":event})
        self.assertEqual(fetch({"request_id":"wrong"}),{"ok":False,"error":"SHARED_EVENT_UNCONFIRMED"})
        self.assertEqual(fetch({}),{**event,"ok":True,"status":"user_shared_response"})
        # Duplicate identical event is permitted, conflicting text is not.
        write_frame(self.process.stdin,{"type":"response.shared","value":event})
        self.assertEqual(fetch({}),{**event,"ok":True,"status":"user_shared_response"})
        write_frame(self.process.stdin,{"type":"response.shared","value":{**event,"answer":"changed"}})
        self.process.wait(timeout=8)
        self.assertFalse(self.endpoint.exists())
