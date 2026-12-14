import json
import unittest
from release_gate import check_approval, unique, GATES, REPO, OWNER_ID

SHA = "a" * 40
URL = f"https://github.com/{REPO}/issues/3#issuecomment-123"
EVIDENCE = f"https://github.com/{REPO}/issues/3#issuecomment-122"

class ApprovalTests(unittest.TestCase):
    def setUp(self):
        self.record = dict(commit=SHA, version="0.2.3", companion_sha256="b" * 64, evidence_url=EVIDENCE, **dict.fromkeys(GATES, "PASS"))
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
