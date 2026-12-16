"""Local launcher invariants; no repeat of the browser or evidence-parser tests."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from mcp_contract.qa_local_gate import (
    detached_snapshot,
    exact_candidate_lock,
    exact_commit,
    qualify_local,
)


@unittest.skipUnless(sys.platform == "linux", "local browser gate is Linux-only")
class LocalGateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.mcp, self.mcp_ref = self.repo("mcp")
        self.sb11, self.sb11_ref = self.repo("sb11")

    def git(self, repo, *args):
        return subprocess.check_output(
            ["git", "-C", str(repo), *args], stderr=subprocess.PIPE, text=True
        ).strip()

    def repo(self, name):
        repo = self.root / name
        repo.mkdir()
        self.git(repo, "init", "-q")
        (repo / "source").write_text(name)
        self.git(repo, "add", "source")
        self.git(
            repo,
            "-c", "user.name=QA",
            "-c", "user.email=qa@example.invalid",
            "commit", "-qm", "fixture",
        )
        return repo, self.git(repo, "rev-parse", "HEAD")

    def test_exact_snapshot_preserves_dirty_checkout_and_cleans_up_on_failure(self):
        (self.mcp / "source").write_text("uncommitted developer changes")
        target = self.root / "isolated"
        self.assertEqual(exact_commit(self.mcp, self.mcp_ref), self.mcp_ref)
        with self.assertRaises(ValueError):
            exact_commit(self.mcp, "main")
        with self.assertRaisesRegex(RuntimeError, "intentional failure"):
            with detached_snapshot(self.mcp, self.mcp_ref, target):
                self.assertEqual((target / "source").read_text(), "mcp")
                self.assertEqual(self.git(target, "rev-parse", "HEAD"), self.mcp_ref)
                (target / "generated").write_text("temporary build")
                raise RuntimeError("intentional failure")
        self.assertFalse(target.exists())
        self.assertEqual((self.mcp / "source").read_text(), "uncommitted developer changes")
        self.assertNotIn(str(target), self.git(self.mcp, "worktree", "list"))

    def test_qualification_runs_once_per_repetition_and_stops_on_first_failure(self):
        evidence = self.root / "evidence"
        calls = []

        def fake_logged(command, cwd, path):
            calls.append((command, cwd, path))
            path.write_text("fixture log")
            if path.name == "run-2.log":
                raise subprocess.CalledProcessError(1, command)

        with patch("mcp_contract.qa_local_gate.logged", side_effect=fake_logged):
            with self.assertRaises(subprocess.CalledProcessError):
                qualify_local(self.mcp, self.sb11, self.mcp_ref, self.sb11_ref, evidence, 3)
        self.assertEqual(
            [path.name for _, _, path in calls],
            ["venv.log", "install.log", "chromium.log", "run-1.log", "run-2.log"],
        )
        self.assertTrue((evidence / "run-2.log").is_file())
        self.assertFalse((evidence / "qualification.json").exists())
        for command, cwd, path in calls:
            if path.name.startswith("run-"):
                self.assertEqual(command[command.index("--repeat") + 1], "1")
                self.assertFalse(cwd.exists())
        self.assertEqual(self.git(self.mcp, "rev-parse", "HEAD"), self.mcp_ref)
        self.assertEqual(self.git(self.sb11, "rev-parse", "HEAD"), self.sb11_ref)

    def test_successful_single_run_uses_exact_refs_for_aggregate(self):
        evidence = self.root / "single"
        calls = []

        def fake_logged(command, cwd, path):
            calls.append((command, path.name))
            path.write_text("fixture log")
            if path.name == "aggregate.log":
                (evidence / "qualification.json").write_text(json.dumps({
                    "status": "PASS",
                    "mcp_revision": self.mcp_ref,
                    "sb11_revision": self.sb11_ref,
                    "requested_repetitions": 1,
                }))

        with patch("mcp_contract.qa_local_gate.logged", side_effect=fake_logged):
            qualify_local(self.mcp, self.sb11, self.mcp_ref, self.sb11_ref, evidence)
        self.assertEqual(
            [name for _, name in calls],
            ["venv.log", "install.log", "chromium.log", "run-1.log", "aggregate.log"],
        )
        command = calls[-1][0]
        for flag, value in (
            ("--mcp-ref", self.mcp_ref),
            ("--sb11-ref", self.sb11_ref),
            ("--repetitions", "1"),
        ):
            self.assertEqual(command[command.index(flag) + 1], value)
        receipt = json.loads((evidence / "qualification.json").read_text())
        self.assertEqual(receipt["status"], "PASS")
        self.assertEqual(receipt["mcp_revision"], self.mcp_ref)
        self.assertEqual(receipt["sb11_revision"], self.sb11_ref)
        self.assertEqual(receipt["requested_repetitions"], 1)

    def test_aggregator_failure_or_wrong_commit_cannot_be_reported_as_pass(self):
        receipts = (
            {
                "status": "FAIL",
                "mcp_revision": self.mcp_ref,
                "sb11_revision": self.sb11_ref,
                "requested_repetitions": 1,
            },
            {
                "status": "PASS",
                "mcp_revision": "0" * 40,
                "sb11_revision": self.sb11_ref,
                "requested_repetitions": 1,
            },
        )
        for index, receipt in enumerate(receipts):
            with self.subTest(receipt=receipt):
                evidence = self.root / f"invalid-receipt-{index}"

                def fake_logged(command, cwd, path):
                    path.write_text("fixture log")
                    if path.name == "aggregate.log":
                        (evidence / "qualification.json").write_text(json.dumps(receipt))

                with patch("mcp_contract.qa_local_gate.logged", side_effect=fake_logged):
                    with self.assertRaisesRegex(
                        RuntimeError, "does not PASS the exact requested commit pair"
                    ):
                        qualify_local(
                            self.mcp, self.sb11, self.mcp_ref, self.sb11_ref, evidence
                        )

    def test_same_exact_commit_pair_cannot_start_duplicate_qualification_process(self):
        child = "\n".join((
            "import sys",
            "from mcp_contract.qa_local_gate import exact_candidate_lock",
            "try:",
            "    with exact_candidate_lock(sys.argv[1], sys.argv[2]):",
            "        raise SystemExit('duplicate lock unexpectedly acquired')",
            "except RuntimeError as exc:",
            "    if 'already running' not in str(exc): raise",
            "    print('LOCK_BLOCKED')",
        ))
        with exact_candidate_lock(self.mcp_ref, self.sb11_ref):
            result = subprocess.run(
                [sys.executable, "-c", child, self.mcp_ref, self.sb11_ref],
                capture_output=True,
                text=True,
                timeout=10,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("LOCK_BLOCKED", result.stdout)
            evidence = self.root / "duplicate-evidence"
            with self.assertRaisesRegex(RuntimeError, "already running"):
                qualify_local(self.mcp, self.sb11, self.mcp_ref, self.sb11_ref, evidence)
            self.assertFalse(
                evidence.exists(),
                "duplicate must be rejected before allocating evidence or browsers",
            )
        # The OS lock must be released when the owning process exits its context.
        with exact_candidate_lock(self.mcp_ref, self.sb11_ref):
            pass

    def test_existing_evidence_is_never_reused_by_launcher(self):
        evidence = self.root / "existing"
        evidence.mkdir()
        (evidence / "result.json").write_text("failed original")
        with self.assertRaises(FileExistsError):
            qualify_local(self.mcp, self.sb11, self.mcp_ref, self.sb11_ref, evidence)
        self.assertEqual((evidence / "result.json").read_text(), "failed original")
