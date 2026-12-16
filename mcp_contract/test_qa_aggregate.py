"""Independent matrix gate checks; synthetic evidence, never actual qualification."""
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from mcp_contract.qa_aggregate import qualify
from mcp_contract.local.suite import TOOLS_LOCAL
from mcp_contract.local.snapshot import NAMES

MCP="a"*40
SB11="b"*40
DIGEST="c"*64
VERSION="2.0.34"


class AggregateTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        for n in (1,2,3):
            d=self.root/f"mcp-twin-{n}"
            d.mkdir()
            r={"status":"PASS","run_id":f"{n:032x}","development_only":False,
               "mcp_revision":MCP,"sb11_revision":SB11,"mcp_version":"0.2.3",
               "mcp_sdk":"1.30.0","playwright":"1.58.0","sb11_version":VERSION,
               "package_sha256":DIGEST,"cli_long_wait":"PASS","requested_runs":1,
               "expected_tools":sorted(TOOLS_LOCAL),"expected_export_tools":sorted(NAMES),
               "sources":{k:{"revision":v,"dirty":False,"changes_sha256":hashlib.sha256(b"").hexdigest()} for k,v in (("mcp",MCP),("sb11",SB11))},
               "runs":[{"run":1,"status":"PASS","tools":sorted(TOOLS_LOCAL),"export_tools":sorted(NAMES),"checks":1,"recovery_checks":1,"capacity_checks":1,"streaming_checks":1,"capture_checks":1,"persistent_checks":1}]}
            (d/"result.json").write_text(json.dumps(r))
            logs={"build.log":"SHA256 "+DIGEST,"contracts.log":"Ran 139 tests in 8.0s\nOK (skipped=1)",
                  "cli-long-wait.log":"MCP_CLI_LONG_WAIT_ALL_PASS",
                  "native-1.log":"PASS test\nMCP_TOOL_COVERAGE "+json.dumps(sorted(TOOLS_LOCAL))+"\nMCP_EXPORT_TOOL_COVERAGE "+json.dumps(sorted(NAMES))+"\nMCP_NATIVE_FAULT_CASES_PASS\nMCP_ULTIMATE_MULTI_CHAT_ALL_PASS\nMCP_NATIVE_BROWSER_ALL_PASS "+VERSION}
            for kind in ("recovery","capacity","streaming"):
                logs[kind+"-1.log"]="PASS test\nMCP_BROWSER_"+kind.upper()+"_ALL_PASS "+VERSION
            logs["capture-1.log"]="CAPTURE_CLONE_E2E_PASS"
            logs["persistent-1.log"]="PERSISTENT_COMPOSER_TWIN_PASS"
            for name,log in logs.items():(d/name).write_text(log+"\n")

    def change(self,**changes):
        p=self.root/"mcp-twin-2"/"result.json"
        r=json.loads(p.read_text());r.update(changes);p.write_text(json.dumps(r))

    def test_exact_three_valid_receipts(self):
        r=qualify(self.root,MCP,SB11)
        self.assertEqual(len(r["runs"]),3)
        self.assertEqual(r["requested_repetitions"],3)
        self.assertEqual(r["package_sha256"],DIGEST)
        self.assertEqual(r["totals"]["all_e2e_checks"],18)
        self.assertEqual(r["totals"]["capture_checks"],3)
        self.assertEqual(r["totals"]["persistent_checks"],3)

    def test_exact_one_valid_receipt_for_fast_gate(self):
        shutil.rmtree(self.root/"mcp-twin-2")
        shutil.rmtree(self.root/"mcp-twin-3")
        r=qualify(self.root,MCP,SB11,repetitions=1)
        self.assertEqual(len(r["runs"]),1)
        self.assertEqual(r["requested_repetitions"],1)
        self.assertEqual(r["runs"][0]["repetition"],"mcp-twin-1")
        self.assertEqual(r["totals"]["all_e2e_checks"],6)

    def test_rejects_wrong_repetition_count(self):
        with self.assertRaises(ValueError):
            qualify(self.root,MCP,SB11,repetitions=1)
        with self.assertRaises(ValueError):
            qualify(self.root,MCP,SB11,repetitions=2)

    def test_rejects_reused_receipt_and_dirty_and_wrong_commit(self):
        p=self.root/"mcp-twin-2"/"result.json"
        old=p.read_text()
        for change in ({"run_id":f"{1:032x}"},{"development_only":True},{"mcp_revision":"d"*40},{"package_sha256":"d"*64},{"status":"FAIL"},{"requested_runs":2}):
            with self.subTest(change=change):
                p.write_text(old);self.change(**change)
                with self.assertRaises(ValueError):qualify(self.root,MCP,SB11)

    def test_rejects_missing_or_inconsistent_logs(self):
        p=self.root/"mcp-twin-2"/"streaming-1.log"
        p.write_text("MCP_BROWSER_STREAMING_ALL_PASS "+VERSION)
        with self.assertRaises(ValueError):qualify(self.root,MCP,SB11)
        p.unlink()
        with self.assertRaises(FileNotFoundError):qualify(self.root,MCP,SB11)

    def test_rejects_missing_capture_or_persistent_evidence(self):
        for name in ("capture-1.log","persistent-1.log"):
            with self.subTest(name=name):
                root=Path(tempfile.mkdtemp())
                self.addCleanup(shutil.rmtree,root,ignore_errors=True)
                for n in (1,2,3):
                    shutil.copytree(self.root/f"mcp-twin-{n}",root/f"mcp-twin-{n}")
                (root/"mcp-twin-2"/name).unlink()
                with self.assertRaises(FileNotFoundError):
                    qualify(root,MCP,SB11)

    def test_rejects_missing_repetition(self):
        (self.root/"mcp-twin-3").rename(self.root/"unrelated")
        with self.assertRaises(ValueError):qualify(self.root,MCP,SB11)


if __name__=="__main__":
    unittest.main()
