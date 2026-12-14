import json
import unittest
from release_gate import check_approval, unique, GATES, REPO, OWNER_ID, PROJECT

SHA = "a" * 40
URL = f"https://github.com/{REPO}/issues/3#issuecomment-123"
EVIDENCE = f"https://github.com/{REPO}/issues/3#issuecomment-122"

class ApprovalTests(unittest.TestCase):
    def setUp(self):
        self.record = dict(project=PROJECT, commit=SHA, version="0.2.3", companion_sha256="b" * 64, evidence_url=EVIDENCE, **dict.fromkeys(GATES, "PASS"))
        self.comment = dict(id=123, html_url=URL, issue_url=f"https://api.github.com/repos/{REPO}/issues/3", user={"id": OWNER_ID}, author_association="MEMBER")

    def check(self, url=URL, sha=SHA, version="0.2.3"):
        self.comment["body"] = "RELEASE-APPROVED\n" + json.dumps(self.record)
        return check_approval(self.comment, url, sha, version)

    def test_valid(self):
        self.assertEqual(self.check(), self.record)

    def test_wrong_owner(self):
        self.comment["user"]["id"] = 42
        with self.assertRaises(ValueError):
            self.check()

    def test_wrong_issue(self):
        self.comment["issue_url"] += "0"
        with self.assertRaises(ValueError):
            self.check()

    def test_stale_sha(self):
        with self.assertRaises(ValueError):
            self.check(sha="c" * 40)

    def test_wrong_version(self):
        with self.assertRaises(ValueError):
            self.check(version="0.2.4")

    def test_hold(self):
        for gate in GATES:
            with self.subTest(gate=gate):
                self.record[gate] = "HOLD"
                with self.assertRaises(ValueError):
                    self.check()
                self.record[gate] = "PASS"

    def test_unrelated_url(self):
        with self.assertRaises(ValueError):
            self.check(url="https://example.com/approval")

    def test_same_comment_as_evidence(self):
        self.record["evidence_url"] = URL
        with self.assertRaises(ValueError):
            self.check()

    def test_invalid_companion_digest(self):
        self.record["companion_sha256"] = "not-a-hash"
        with self.assertRaises(ValueError):
            self.check()

    def test_missing_field(self):
        del self.record["windows_live"]
        with self.assertRaises(ValueError):
            self.check()

    def test_duplicate_json_keys(self):
        with self.assertRaises(ValueError):
            json.loads('{"commit":"a","commit":"b"}', object_pairs_hook=unique)


class PackagePreviewTests(unittest.TestCase):
    def setUp(self):
        from release_gate import PACKAGE_GATES, PACKAGE_SCOPE
        self.record = dict(project=PROJECT, commit=SHA, version="0.2.3", scope=PACKAGE_SCOPE,
                           evidence_url=EVIDENCE, **dict.fromkeys(PACKAGE_GATES, "PASS"))
        self.comment = dict(id=123, html_url=URL,
                            issue_url=f"https://api.github.com/repos/{REPO}/issues/3",
                            user={"id": OWNER_ID}, author_association="MEMBER")

    def check(self, sha=SHA, version="0.2.3"):
        self.comment["body"] = "PACKAGE-RELEASE-APPROVED\n" + json.dumps(self.record)
        return check_approval(self.comment, URL, sha, version)

    def test_exact_package_only(self):
        self.assertEqual(self.check(), self.record)

    def test_no_fake_windows_or_linux_pass(self):
        self.record["windows_live"] = "PASS"
        with self.assertRaises(ValueError):
            self.check()

    def test_missing_package_gate(self):
        del self.record["security_validation"]
        with self.assertRaises(ValueError):
            self.check()

    def test_hold_security(self):
        self.record["security_validation"] = "HOLD"
        with self.assertRaises(ValueError):
            self.check()

    def test_stale_commit(self):
        with self.assertRaises(ValueError):
            self.check(sha="c" * 40)

    def test_other_version(self):
        self.record["version"] = "0.2.5"
        with self.assertRaises(ValueError):
            self.check(version="0.2.5")

    def test_exact_registry_correction(self):
        self.record["version"] = "0.2.4"
        self.assertEqual(self.check(version="0.2.4"), self.record)

    def test_old_approval_cannot_publish_correction(self):
        with self.assertRaises(ValueError):
            self.check(version="0.2.4")

    def test_wrong_owner(self):
        self.comment["user"]["id"] = 42
        with self.assertRaises(ValueError):
            self.check()

    def test_wrong_scope(self):
        self.record["scope"] = "full-integration"
        with self.assertRaises(ValueError):
            self.check()

    def test_separate_evidence(self):
        self.record["evidence_url"] = URL
        with self.assertRaises(ValueError):
            self.check()

    def test_live_requires_correct_evidence_and_current_main(self):
        from unittest.mock import patch
        from release_gate import check_live
        self.check()
        report = {"html_url": EVIDENCE, "issue_url": self.comment["issue_url"],
                  "body": "PACKAGE-ACCEPTANCE: PASS\n" + SHA + " 0.2.3 " + PROJECT + " package-only-preview"}
        env = dict(GITHUB_REPOSITORY=REPO, GITHUB_REF="refs/heads/main", GH_TOKEN="test-only")
        with patch.dict("os.environ", env), patch("release_gate.get_json", side_effect=[self.comment, report, {"object":{"sha":SHA}}]):
            check_live(URL, SHA, "0.2.3")
        for bad in ("HOLD", "RELEASE-ACCEPTANCE: PASS\n" + SHA, "PACKAGE-ACCEPTANCE: PASS\n" + SHA):
            with self.subTest(bad=bad), patch.dict("os.environ", env), patch("release_gate.get_json", side_effect=[self.comment, dict(report, body=bad)]), self.assertRaises(ValueError):
                check_live(URL, SHA, "0.2.3")
        with patch.dict("os.environ", env), patch("release_gate.get_json", side_effect=[self.comment, report, {"object":{"sha":"c"*40}}]), self.assertRaises(ValueError):
            check_live(URL, SHA, "0.2.3")

    def test_wrong_project(self):
        self.record["project"] = "sb11-local-mcp"
        with self.assertRaises(ValueError):
            self.check()

    def test_issue_comment_never_publishes(self):
        import os, tempfile
        from pathlib import Path
        from unittest.mock import patch
        from release_gate import gate
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            event = p / "event.json"
            event.write_text(json.dumps({"comment":{"html_url":URL}}))
            env = dict(GITHUB_EVENT_PATH=str(event), GITHUB_EVENT_NAME="issue_comment",
                       GITHUB_OUTPUT=str(p/"out"), GITHUB_STEP_SUMMARY=str(p/"summary"),
                       GITHUB_SHA=SHA)
            with patch.dict(os.environ, env), patch("release_gate.check_live") as approval:
                gate("0.2.3")
                approval.assert_not_called()
            self.assertIn("publish=false", (p/"out").read_text())
