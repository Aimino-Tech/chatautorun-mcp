"""Offline selected-export boundaries; real ZIPs, no remote access."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import warnings
import zipfile

from mcp_contract.local import export_parser
from mcp_contract.local.snapshot import load, execute
from mcp_contract import test_snapshot as fixture


class ExportBoundaries(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)

    def json_export(self, raw):
        p=self.root/"conversations.json"
        p.write_text(json.dumps(raw,ensure_ascii=False),encoding="utf-8")
        return p

    def zip_export(self, entries):
        p=self.root/"export.zip"
        with zipfile.ZipFile(p,"w",compression=zipfile.ZIP_DEFLATED) as z:
            for name,raw in entries:
                z.writestr(name,json.dumps(raw,ensure_ascii=False))
        return p

    def test_select_exact_conversation_across_zip_shards(self):
        p=self.zip_export([("nested/conversations-1.json",[{"id":"other","title":"private other"}]),
                           ("nested/conversations-2.json",[fixture.fixture()]),
                           ("irrelevant.json",[fixture.fixture()])])
        s=load(p,"chat-a")
        self.assertEqual(s.result(fixture.J)["answer"],"Exact answer")
        self.assertNotIn("private other",json.dumps(s.history(20)))
        self.assertFalse(s.info()["live"])
        self.assertEqual(s.source_hash,export_parser.sha(json.dumps([fixture.fixture()],ensure_ascii=False).encode()))

    def test_duplicate_selected_conversation_across_shards_and_duplicate_members(self):
        p=self.zip_export([("conversations-1.json",[fixture.fixture()]),
                           ("conversations-2.json",[fixture.fixture()])])
        with self.assertRaisesRegex(ValueError,"duplicate selected"):load(p,"chat-a")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore",UserWarning)
            p=self.zip_export([("conversations.json",[fixture.fixture()]),
                               ("conversations.json",[fixture.fixture()])])
        with self.assertRaisesRegex(ValueError,"duplicate archive"):load(p,"chat-a")

    def test_missing_and_oversized_exports_fail_closed(self):
        p=self.zip_export([("other.json",[fixture.fixture()])])
        with self.assertRaisesRegex(ValueError,"no conversation"):load(p,"chat-a")
        p=self.json_export([{"id":"different"}])
        with self.assertRaisesRegex(ValueError,"absent"):load(p,"chat-a")
        with patch.object(export_parser,"LIMIT",16):
            p=self.json_export([{"id":"chat-a","x":"x"*16}])
            with self.assertRaisesRegex(ValueError,"limit"):load(p,"chat-a")
            p=self.zip_export([("conversations.json",["x"*10000])])
            with self.assertRaisesRegex(ValueError,"oversized|archive limit"):load(p,"chat-a")
        p=self.root/"export.txt";p.write_text("[]")
        with self.assertRaisesRegex(ValueError,"select ZIP or JSON"):load(p,"chat-a")

    def test_cycle_and_missing_current_path_rejected(self):
        c=fixture.fixture()
        c["mapping"]["root"]["parent"]="a";c["mapping"]["a"]["children"]=["root"]
        with self.assertRaisesRegex(ValueError,"incomplete export graph"):load(self.json_export([c]),"chat-a")
        c=fixture.fixture();c["current_node"]="unavailable"
        with self.assertRaisesRegex(ValueError,"incomplete export graph"):load(self.json_export([c]),"chat-a")

    def test_partial_unsupported_assistant_parts_are_not_an_exact_response(self):
        c=fixture.fixture()
        c["mapping"]["a"]["message"]["content"]["parts"]=["Visible fragment",{"unsupported_payload":{"text":"missing continuation"}}]
        s=load(self.json_export([c]),"chat-a")
        self.assertNotIn("answer",s.result(fixture.J))
        self.assertNotIn("Visible fragment",json.dumps(s.history(20)))

    def test_duplicate_json_keys_cannot_silently_change_exact_answer(self):
        p=self.root/"conversations.json"
        raw=json.dumps([fixture.fixture()]).replace('"parts": ["Exact answer"]','"parts": ["Wrong answer"], "parts": ["Exact answer"]')
        self.assertIn('"parts": ["Wrong answer"], "parts"',raw)
        p.write_text(raw,encoding="utf-8")
        with self.assertRaisesRegex(ValueError,"duplicate JSON"):load(p,"chat-a")

    async def test_changed_job_receipt_during_offline_read_is_not_released(self):
        from dataclasses import replace
        s=load(self.json_export([fixture.fixture()]),"chat-a")
        a=fixture.Adapter()
        calls=0
        async def changed(*args):
            nonlocal calls
            calls+=1
            return fixture.J if calls==1 else replace(fixture.J,revision=2)
        a.queue.get=changed
        r=(await execute(a,"owner",s,"get_exported_response",{"job_id":"job"})).structuredContent
        self.assertEqual(r["error"],"RECEIPT_CHANGED")
        self.assertNotIn("answer",r)
