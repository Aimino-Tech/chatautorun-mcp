"""Fail-closed release automation. Owner attests reviewed live evidence."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import tomllib
import urllib.error
import urllib.request

REPO = "Aimino-Tech/chatautorun-mcp"
OWNER_ID = 178603690
PROJECT = "chatautorun-mcp"
PREFIX = "RELEASE-APPROVED\n"
PACKAGE_PREFIX = "PACKAGE-RELEASE-APPROVED\n"
PACKAGE_GATES = ("build", "security_validation", "mcp_sdk", "clean_installation")
PACKAGE_SCOPE = "package-only-preview"
LINK = re.compile(r"https://github\.com/Aimino-Tech/chatautorun-mcp/issues/3#issuecomment-([1-9][0-9]*)")
GATES = ("linux_live", "windows_live", "revocation", "three_clean_companion_receipts", "security_and_distribution", "public_setup_links")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON field")
        result[key] = value
    return result


def metadata():
    with open("pyproject.toml", "rb") as f:
        project = tomllib.load(f)["project"]
    require(project["name"] == PROJECT, "unexpected distribution")
    version = project["version"]
    require(re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:[ab][0-9]+|rc[0-9]+)?", version), "unsupported release version")
    return version


def get_json(url, token=None):
    headers = {"Accept": "application/json", "User-Agent": "chatautorun-release-gate"}
    if token:
        headers["Authorization"] = "Bearer " + token
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=15) as response:
        return json.load(response, object_pairs_hook=unique)


def check_approval(comment, url, sha, version):
    match = LINK.fullmatch(url)
    require(match and comment.get("id") == int(match[1]), "expected release issue approval URL")
    require(comment.get("html_url") == url and comment.get("issue_url") == f"https://api.github.com/repos/{REPO}/issues/3", "wrong issue")
    require(comment.get("user", {}).get("id") == OWNER_ID and comment.get("author_association") in ("OWNER", "MEMBER", "COLLABORATOR"), "approval is not from release owner")
    body = comment.get("body", "")
    package = body.startswith(PACKAGE_PREFIX)
    require(package or body.startswith(PREFIX), "release approval marker missing")
    record = json.loads(body[len(PACKAGE_PREFIX if package else PREFIX):], object_pairs_hook=unique)
    gates = PACKAGE_GATES if package else GATES
    fields = {"project", "commit", "version", "evidence_url", *gates}
    fields |= {"scope"} if package else {"companion_sha256"}
    require(isinstance(record, dict) and set(record) == fields, "approval schema mismatch")
    require(re.fullmatch(r"[0-9a-f]{40}", sha) and record["commit"] == sha and record["version"] == version, "stale release SHA/version")
    require(record["project"] == PROJECT, "wrong distribution approval")
    if package:
        require(version in ("0.2.3", "0.2.4") and record["scope"] == PACKAGE_SCOPE, "package-only preview is restricted to v0.2.3 and the registry-marker correction v0.2.4")
    else:
        digest = record["companion_sha256"]
        require(isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest), "invalid companion SHA256")
    link = record["evidence_url"]
    require(isinstance(link, str) and LINK.fullmatch(link) and link != url, "separate evidence comment required")
    require(all(record[key] == "PASS" for key in gates), "every required gate must be explicitly approved")
    return record


def check_live(url, sha, version):
    require(os.environ["GITHUB_REPOSITORY"] == REPO and os.environ["GITHUB_REF"] == "refs/heads/main", "publication restricted to OSS main")
    match = LINK.fullmatch(url)
    require(match, "expected owner approval comment URL on release issue #3 (PACKAGE-RELEASE-APPROVED for v0.2.3/v0.2.4 preview, or RELEASE-APPROVED for full integration)")
    token = os.environ["GH_TOKEN"]
    base = f"https://api.github.com/repos/{REPO}"
    comment = get_json(f"{base}/issues/comments/{match[1]}", token)
    record = check_approval(comment, url, sha, version)
    evidence = get_json(f"{base}/issues/comments/{LINK.fullmatch(record['evidence_url'])[1]}", token)
    require(evidence.get("html_url") == record["evidence_url"] and evidence.get("issue_url") == comment["issue_url"], "wrong evidence issue")
    report = evidence.get("body", "")
    if record.get("scope") == PACKAGE_SCOPE:
        require(report.startswith("PACKAGE-ACCEPTANCE: PASS\n") and sha in report and version in report and PROJECT in report and PACKAGE_SCOPE in report, "exact package-only PASS report missing")
    else:
        require(report.startswith("RELEASE-ACCEPTANCE: PASS\n") and sha in report and PROJECT in report and record["companion_sha256"] in report, "exact-release PASS report missing")
    require(get_json(f"{base}/git/ref/heads/main", token)["object"]["sha"] == sha, "main advanced: requalify before publishing")


def pypi(version):
    return get_json(f"https://pypi.org/pypi/{PROJECT}/{version}/json")


def gate(version):
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    kind = os.environ["GITHUB_EVENT_NAME"]
    inputs = event.get("inputs") or {}
    publish = kind == "workflow_dispatch" and inputs.get("publish") in ("true", True)
    url = ""
    if publish:
        url = inputs.get("acceptance_evidence", "")
        check_live(url, os.environ["GITHUB_SHA"], version)
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
        f.write(f"publish={str(publish).lower()}\napproval_url={url}\n")
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
        f.write(f"## Release {version}\n\nCommit: {os.environ['GITHUB_SHA']}\n\n")
        f.write("Approval validated; all build jobs must pass.\n" if publish else "BUILD ONLY — awaits exact-release owner approval on issue #3.\n")


def prepublish(version):
    require(os.environ["GITHUB_EVENT_NAME"] == "workflow_dispatch", "manual dispatch required for Trusted Publishing")
    check_live(os.environ["APPROVAL_URL"], os.environ["GITHUB_SHA"], version)
    try:
        pypi(version)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return
        raise
    raise ValueError("version already exists; refusing duplicate upload")


def verify(version):
    for i in range(60):
        try:
            data = pypi(version)
            break
        except urllib.error.HTTPError as error:
            if error.code != 404 or i == 59:
                raise
            time.sleep(5)
    require(data["info"]["name"] == PROJECT and data["info"]["version"] == version, "unexpected package")
    local = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in Path("dist").iterdir() if p.is_file()}
    remote = {p["filename"]: p["digests"]["sha256"] for p in data["urls"]}
    require(len(local) == 2 and local == remote, "published file hashes differ")
    with tempfile.TemporaryDirectory() as work:
        subprocess.run([sys.executable, "-m", "venv", "venv"], cwd=work, check=True)
        py = str(Path(work) / "venv/bin/python")
        subprocess.run([py, "-m", "pip", "--isolated", "install", "--no-cache-dir", "--index-url", "https://pypi.org/simple", f"{PROJECT}=={version}"], cwd=work, check=True)
        subprocess.run([py, "-I", "-c", "import importlib.metadata as m,sys; assert m.version(sys.argv[2]) == sys.argv[1]", version, PROJECT], cwd=work, check=True)
        for cmd in ("chatautorun-mcp", "chatautorun-install", "chatautorun-check"):
            subprocess.run([str(Path(work) / "venv/bin" / cmd), "--help"], cwd=work, check=True)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
        f.write(f"PUBLIC PACKAGE VERIFIED: {PROJECT} {version}; file hashes and clean public CLI installation PASS. Browser live test remains separate.\n")


if __name__ == "__main__":
    {"gate": gate, "prepublish": prepublish, "verify": verify}[sys.argv[1]](metadata())
