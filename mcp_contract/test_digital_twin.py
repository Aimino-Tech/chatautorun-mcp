"""Orchestration regressions; these do not replace the real browser gate."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from mcp_contract.digital_twin import main


class DigitalTwinRunnerTest(unittest.TestCase):
    def test_missing_companion_is_not_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(SystemExit) as exc, patch("sys.stderr"):
                main(["--sb11-root", d])
            self.assertEqual(exc.exception.code, 2)

    def test_zero_repetitions_is_not_success(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(SystemExit) as exc, patch("sys.stderr"):
                main(["--sb11-root", d, "--repeat", "0"])
            self.assertEqual(exc.exception.code, 2)


class EvidenceVerificationTest(unittest.TestCase):
    def fixture(self):
        import json
        from mcp_contract.local.suite import TOOLS_LOCAL
        from mcp_contract.local.snapshot import NAMES
        return [
            "MCP_TOOL_COVERAGE "+json.dumps(sorted(TOOLS_LOCAL)),
            "MCP_EXPORT_TOOL_COVERAGE "+json.dumps(sorted(NAMES)),
            "MCP_NATIVE_FAULT_CASES_PASS",
            "MCP_ULTIMATE_MULTI_CHAT_ALL_PASS",
            "MCP_NATIVE_BROWSER_ALL_PASS 2.0.32",
        ]

    def test_requires_all_live_and_optional_tools(self):
        from mcp_contract.digital_twin import verify_probe_output
        lines=self.fixture()
        result=verify_probe_output("\n".join(lines),"2.0.32")
        self.assertEqual(len(result["tools"]),17)
        self.assertEqual(len(result["export_tools"]),2)
        for i in range(len(lines)):
            with self.subTest(missing=i),self.assertRaises(RuntimeError):
                verify_probe_output("\n".join(lines[:i]+lines[i+1:]),"2.0.32")

    def test_rejects_duplicate_wrong_version_and_false_coverage(self):
        import json
        from mcp_contract.digital_twin import verify_probe_output
        lines=self.fixture()
        variants=[lines+[lines[0]],lines+[lines[1]],lines+[lines[-1]],
                  ["MCP_TOOL_COVERAGE []",*lines[1:]],
                  [lines[0],"MCP_EXPORT_TOOL_COVERAGE "+json.dumps(["read_conversation","read_conversation"]),*lines[2:]]]
        for variant in variants:
            with self.subTest(variant=variant),self.assertRaises(RuntimeError):
                verify_probe_output("\n".join(variant),"2.0.32")
        with self.assertRaises(RuntimeError):
            verify_probe_output("\n".join(lines),"2.0.33")

    def test_browser_recovery_marker_mandatory(self):
        from mcp_contract.digital_twin import verify_recovery_output
        self.assertEqual(verify_recovery_output("PASS recovered\nMCP_BROWSER_RECOVERY_ALL_PASS 2.0.33", "2.0.33"), 1)
        for value in ("PASS recovered", "MCP_BROWSER_RECOVERY_ALL_PASS 2.0.32",
                      "MCP_BROWSER_RECOVERY_ALL_PASS 2.0.33\nMCP_BROWSER_RECOVERY_ALL_PASS 2.0.33"):
            with self.subTest(value=value), self.assertRaises(RuntimeError):
                verify_recovery_output(value, "2.0.33")

    def test_capacity_marker_mandatory(self):
        from mcp_contract.digital_twin import verify_capacity_output
        self.assertEqual(verify_capacity_output("PASS capacity\nMCP_BROWSER_CAPACITY_ALL_PASS 2.0.33", "2.0.33"), 1)
        for value in ("PASS capacity", "MCP_BROWSER_CAPACITY_ALL_PASS 2.0.32",
                      "MCP_BROWSER_CAPACITY_ALL_PASS 2.0.33\nMCP_BROWSER_CAPACITY_ALL_PASS 2.0.33"):
            with self.subTest(value=value), self.assertRaises(RuntimeError):
                verify_capacity_output(value, "2.0.33")

    def test_source_identity_changes_when_code_changes_but_not_build_outputs(self):
        import subprocess
        from mcp_contract.digital_twin import source_identity
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            def git(*args):
                subprocess.run(["git","-C",d,*args],check=True,capture_output=True)
            git("init")
            (root/"code.py").write_text("x=1")
            git("add","code.py")
            git("-c","user.email=qa@example.invalid","-c","user.name=QA","commit","-m","fixture")
            initial=source_identity(root)
            self.assertFalse(initial["dirty"])
            (root/"dist").mkdir()
            (root/"dist"/"build.zip").write_bytes(b"synthetic build")
            self.assertEqual(initial,source_identity(root))
            (root/"code.py").write_text("x=2")
            modified=source_identity(root)
            self.assertTrue(modified["dirty"])
            self.assertNotEqual(initial["changes_sha256"],modified["changes_sha256"])
            (root/"new_test.py").write_text("assert True")
            self.assertNotEqual(modified["changes_sha256"],source_identity(root)["changes_sha256"])

    def test_streaming_marker_mandatory(self):
        from mcp_contract.digital_twin import verify_streaming_output
        self.assertEqual(verify_streaming_output("PASS final\nMCP_BROWSER_STREAMING_ALL_PASS 2.0.33", "2.0.33"), 1)
        for value in ("PASS partial", "MCP_BROWSER_STREAMING_ALL_PASS 2.0.32",
                      "MCP_BROWSER_STREAMING_ALL_PASS 2.0.33\nMCP_BROWSER_STREAMING_ALL_PASS 2.0.33"):
            with self.subTest(value=value), self.assertRaises(RuntimeError):
                verify_streaming_output(value, "2.0.33")
