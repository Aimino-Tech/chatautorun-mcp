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


class BrowserStepTimeoutTests(unittest.TestCase):
    def test_every_real_browser_phase_has_one_explicit_bounded_timeout(self):
        from mcp_contract.digital_twin import BROWSER_STEP_TIMEOUTS, browser_step_timeout
        expected = {
            "tests/mcp_native_browser_probe.py",
            "tests/mcp_browser_recovery_e2e.py",
            "tests/mcp_browser_capacity_e2e.py",
            "tests/mcp_browser_streaming_e2e.py",
            "tests/browser_capture_clone_e2e.py",
            "tests/browser_persistent_composer_e2e.py",
        }
        self.assertEqual(set(BROWSER_STEP_TIMEOUTS), expected)
        self.assertEqual(browser_step_timeout("tests/mcp_browser_recovery_e2e.py"), 180)
        self.assertTrue(all(0 < value <= 480 for value in BROWSER_STEP_TIMEOUTS.values()))
        with self.assertRaisesRegex(ValueError, "No explicit Digital Twin timeout"):
            browser_step_timeout("tests/unknown_browser_phase.py")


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

    def test_existing_evidence_is_never_overwritten(self):
        from mcp_contract.digital_twin import claim_evidence
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"new"/"run"
            claim_evidence(root)
            receipt=root/"result.json"
            receipt.write_text('{"status":"FAIL"}')
            with self.assertRaises(FileExistsError):claim_evidence(root)
            self.assertEqual(receipt.read_text(),'{"status":"FAIL"}')

    def test_package_mutation_invalidates_evidence(self):
        import hashlib
        from mcp_contract.digital_twin import verify_package
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"extension.zip"
            p.write_bytes(b"candidate")
            expected=hashlib.sha256(p.read_bytes()).hexdigest()
            verify_package(p,expected)
            p.write_bytes(b"other candidate")
            with self.assertRaisesRegex(RuntimeError,"changed"):verify_package(p,expected)

    @unittest.skipUnless(__import__("sys").platform=="linux","Linux process group")
    def test_real_step_failure_timeout_and_log_preservation(self):
        import sys
        from mcp_contract.digital_twin import run_step
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            log=root/"failed.log"
            with self.assertRaisesRegex(RuntimeError,"exited 7"):
                run_step([sys.executable,"-c","print('original evidence');raise SystemExit(7)"],root,log)
            self.assertIn("original evidence",log.read_text())
            with self.assertRaises(FileExistsError):
                run_step([sys.executable,"-c","print('replacement')"],root,log)
            self.assertNotIn("replacement",log.read_text())
            with self.assertRaisesRegex(RuntimeError,"timed out"):
                run_step([sys.executable,"-c","import time;print('started',flush=True);time.sleep(30)"],root,root/"timeout.log",timeout=.4)
            self.assertIn("started",(root/"timeout.log").read_text())

    def test_optimized_runner_refuses_disabled_assertions(self):
        import subprocess,sys
        with tempfile.TemporaryDirectory() as d:
            r=subprocess.run([sys.executable,"-O","-m","mcp_contract.digital_twin","--sb11-root",d],capture_output=True,text=True,timeout=10)
            self.assertEqual(r.returncode,2)
            self.assertIn("optimization disables browser assertions",r.stderr)


class CaptureEvidenceVerificationTest(unittest.TestCase):
    def test_requires_exactly_one_capture_clone_pass(self):
        from mcp_contract.digital_twin import verify_capture_output
        self.assertEqual(verify_capture_output("CAPTURE_CLONE_E2E_PASS"), 1)
        for value in ("", "CAPTURE_CLONE_E2E_PASS\nCAPTURE_CLONE_E2E_PASS",
                      "FAIL CAPTURE_CLONE_E2E_PASS"):
            with self.subTest(value=value), self.assertRaises(RuntimeError):
                verify_capture_output(value)


class PersistentComposerEvidenceVerificationTest(unittest.TestCase):
    def test_requires_exactly_one_persistent_composer_pass(self):
        from mcp_contract.digital_twin import verify_persistent_composer_output
        self.assertEqual(verify_persistent_composer_output("PERSISTENT_COMPOSER_TWIN_PASS"), 1)
        for value in ("", "PERSISTENT_COMPOSER_TWIN_PASS\nPERSISTENT_COMPOSER_TWIN_PASS",
                      "FAIL PERSISTENT_COMPOSER_TWIN_PASS"):
            with self.subTest(value=value), self.assertRaises(RuntimeError):
                verify_persistent_composer_output(value)


class CheckoutIsolationTest(unittest.TestCase):
    def test_sibling_candidates_allowed_nested_and_identical_rejected(self):
        from mcp_contract.digital_twin import validate_checkout_roots
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            mcp, sb11 = root / "mcp", root / "sb11"
            mcp.mkdir(); sb11.mkdir()
            validate_checkout_roots(mcp, sb11)
            for left, right in ((mcp, mcp), (mcp, mcp / "sb11"),
                                (sb11 / "mcp", sb11)):
                with self.subTest(left=left, right=right):
                    with self.assertRaisesRegex(ValueError, "non-nested"):
                        validate_checkout_roots(left, right)

    def test_cli_rejects_nested_checkout_before_package_or_browser_setup(self):
        import subprocess, sys
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            result = subprocess.run([sys.executable, "-m", "mcp_contract.digital_twin",
                                     "--mcp-root", str(root), "--sb11-root", str(root / "sb11")],
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 2)
            self.assertIn("non-nested", result.stderr)
