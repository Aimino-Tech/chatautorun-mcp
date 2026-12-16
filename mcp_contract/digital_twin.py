"""Run this MCP candidate's contracts and the canonical SB11 native-browser twin.

No local fixture is substituted for the actual companion. Install this candidate
into the isolated Python environment before calling this module.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
import uuid

from mcp_contract.local.suite import TOOLS_LOCAL
from mcp_contract.local.snapshot import NAMES as EXPORT_TOOLS


# Browser phases have distinct, explicit budgets. The native multi-chat probe is
# intentionally the longest; a dormant service-worker or browser lifecycle wait
# must not consume the old generic 10-minute subprocess budget.
BROWSER_STEP_TIMEOUTS = {
    "tests/mcp_native_browser_probe.py": 480,
    "tests/mcp_browser_recovery_e2e.py": 180,
    "tests/mcp_browser_capacity_e2e.py": 300,
    "tests/mcp_browser_streaming_e2e.py": 300,
    "tests/browser_capture_clone_e2e.py": 180,
    "tests/browser_persistent_composer_e2e.py": 240,
}


def browser_step_timeout(script):
    try:
        return BROWSER_STEP_TIMEOUTS[script]
    except KeyError as exc:
        raise ValueError(f"No explicit Digital Twin timeout configured for {script}") from exc


def run_step(command, cwd, evidence, *, env=None, timeout=600):
    print("RUN", " ".join(map(str, command)), flush=True)
    with evidence.open("x", encoding="utf-8") as log:
        proc = subprocess.Popen(command, cwd=cwd, env=env, stdout=log,
                                stderr=subprocess.STDOUT, text=True, start_new_session=True)
        try:
            rc = proc.wait(timeout=timeout)
        except BaseException as exc:
            # Also clean up interrupted runs, not just ordinary deadlines.
            try:os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:pass
            proc.wait()
            if isinstance(exc, subprocess.TimeoutExpired):
                raise RuntimeError(f"Step timed out; see {evidence}") from exc
            raise
    contents = evidence.read_text(encoding="utf-8", errors="replace")
    print(contents, end="", flush=True)
    if rc:
        raise RuntimeError(f"Step exited {rc}; see {evidence}")
    return contents


def git_head(root):
    return subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
    ).strip()



def verify_probe_output(output, version):
    """Fail closed on missing, duplicate, or unexpected coverage evidence."""
    def coverage(prefix, expected):
        markers = re.findall(r"^" + prefix + r" (.+)$", output, re.M)
        if len(markers) != 1:
            raise RuntimeError(f"Missing or duplicate {prefix} marker")
        values = json.loads(markers[0])
        if not isinstance(values, list) or len(values) != len(expected) or set(values) != expected:
            raise RuntimeError(f"Incomplete or invalid {prefix} coverage")
        return values
    live = coverage("MCP_TOOL_COVERAGE", TOOLS_LOCAL)
    exported = coverage("MCP_EXPORT_TOOL_COVERAGE", EXPORT_TOOLS)
    if output.splitlines().count("MCP_NATIVE_FAULT_CASES_PASS") != 1:
        raise RuntimeError("Missing or duplicate fault-case completion marker")
    if output.splitlines().count("MCP_ULTIMATE_MULTI_CHAT_ALL_PASS") != 1:
        raise RuntimeError("Missing or duplicate multi-chat completion marker")
    if output.splitlines().count(f"MCP_NATIVE_BROWSER_ALL_PASS {version}") != 1:
        raise RuntimeError("No exact-version terminal PASS")
    return dict(tools=live, export_tools=exported,
                checks=len(re.findall(r"^PASS ", output, re.M)))

def verify_recovery_output(output, version):
    marker = f"MCP_BROWSER_RECOVERY_ALL_PASS {version}"
    if output.splitlines().count(marker) != 1:
        raise RuntimeError("Missing or duplicate exact-version browser recovery PASS")
    return len(re.findall(r"^PASS ", output, re.M))


def verify_capacity_output(output, version):
    marker = f"MCP_BROWSER_CAPACITY_ALL_PASS {version}"
    if output.splitlines().count(marker) != 1:
        raise RuntimeError("Missing or duplicate exact-version browser capacity PASS")
    return len(re.findall(r"^PASS ", output, re.M))


def verify_streaming_output(output, version):
    marker = f"MCP_BROWSER_STREAMING_ALL_PASS {version}"
    if output.splitlines().count(marker) != 1:
        raise RuntimeError("Missing or duplicate exact-version browser streaming PASS")
    return len(re.findall(r"^PASS ", output, re.M))


def verify_capture_output(output):
    """Require the provider-toolbar clone regression to complete exactly once."""
    marker = "CAPTURE_CLONE_E2E_PASS"
    if output.splitlines().count(marker) != 1:
        raise RuntimeError("Missing or duplicate browser capture-clone PASS")
    return len(re.findall(r"^PASS ", output, re.M)) or 1


def verify_persistent_composer_output(output):
    """Require the bounded Persistent composer lifecycle/UI regression."""
    marker = "PERSISTENT_COMPOSER_TWIN_PASS"
    if output.splitlines().count(marker) != 1:
        raise RuntimeError("Missing or duplicate Persistent composer Digital Twin PASS")
    return len(re.findall(r"^PASS ", output, re.M)) or 1


def validate_checkout_roots(mcp_root, sb11_root):
    """Keep the two independently versioned candidates out of each other."""
    mcp_root, sb11_root = mcp_root.resolve(), sb11_root.resolve()
    if (mcp_root == sb11_root or mcp_root in sb11_root.parents
            or sb11_root in mcp_root.parents):
        raise ValueError("MCP and SB11 source checkouts must be separate, non-nested directories")


def source_identity(root):
    # The Git revision alone is insufficient for a dirty development checkout.
    # Record the exact source changes, excluding only generated output paths.
    args = ["git", "-C", str(root)]
    paths = [".", ":(exclude)dist", ":(exclude)artifacts"]
    status = subprocess.check_output(args + ["status", "--porcelain", "--untracked-files=all", "--", *paths], text=True)
    diff = subprocess.check_output(args + ["diff", "--binary", "HEAD", "--", *paths])
    names = subprocess.check_output(args + ["ls-files", "--others", "--exclude-standard", "-z", "--", *paths]).split(b"\0")
    digest = hashlib.sha256(diff)
    for name in sorted(n for n in names if n):
        file = root / os.fsdecode(name)
        digest.update(name + b"\0" + hashlib.sha256(file.read_bytes()).digest())
    return {"revision": git_head(root), "dirty": bool(status), "changes_sha256": digest.hexdigest()}


def claim_evidence(path):
    # A caller must never overwrite a failed or concurrently running receipt.
    path.parent.mkdir(parents=True, exist_ok=True)
    path.mkdir(exist_ok=False)


def verify_package(package, expected_digest):
    if hashlib.sha256(package.read_bytes()).hexdigest() != expected_digest:
        raise RuntimeError("Packaged extension changed during qualification")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sb11-root", required=True, type=Path,
                        help="Checkout containing the existing SB11 Digital Twin")
    parser.add_argument("--mcp-root", type=Path, default=Path.cwd(),
                        help="Source checkout of the installed MCP candidate")
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--allow-dirty", action="store_true", help="Development only; record exact uncommitted source identity")
    parser.add_argument("--evidence-dir", type=Path, default=None,
                        help="Fresh evidence directory (default: unique run directory)")
    args = parser.parse_args(argv)
    sb11, mcp_root = args.sb11_root.resolve(), args.mcp_root.resolve()
    try:
        validate_checkout_roots(mcp_root, sb11)
    except ValueError as exc:
        parser.error(str(exc))
    from datetime import datetime, timezone
    evidence = (args.evidence_dir or Path("artifacts/mcp-twin") /
                datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")).resolve()
    if sys.flags.optimize:
        parser.error("Python optimization disables browser assertions; run without -O")
    if not 1 <= args.repeat <= 20:
        parser.error("--repeat must be 1..20")
    required = (sb11 / "tests/mcp_native_browser_probe.py",
                sb11 / "tests/mcp_browser_recovery_e2e.py",
                sb11 / "tests/mcp_browser_capacity_e2e.py",
                sb11 / "tests/mcp_browser_streaming_e2e.py",
                sb11 / "tests/browser_capture_clone_e2e.py",
                sb11 / "tests/browser_persistent_composer_e2e.py",
                sb11 / "tests/fixtures/chatgpt-queue.html",
                sb11 / "tools/build_store.py",
                mcp_root / "mcp_contract/local/server.py")
    if not all(p.is_file() for p in required):
        parser.error("Both actual source checkouts and the canonical twin are required")
    if sys.platform != "linux":
        parser.error("The native Chromium twin currently supports Linux")
    sources = {"mcp": source_identity(mcp_root), "sb11": source_identity(sb11)}
    if not args.allow_dirty and any(x["dirty"] for x in sources.values()):
        parser.error("Dirty source checkout; commit changes or explicitly use --allow-dirty for development")
    from playwright.sync_api import sync_playwright
    try:claim_evidence(evidence)
    except FileExistsError:parser.error("Evidence directory already exists; choose a fresh directory")
    print("EVIDENCE", evidence, flush=True)
    result_path = evidence / "result.json"
    result = {
        "status": "RUNNING", "run_id": uuid.uuid4().hex, "mcp_revision": git_head(mcp_root),
        "sb11_revision": git_head(sb11),
        "mcp_version": importlib.metadata.version("chatautorun-mcp"),
        "mcp_sdk": importlib.metadata.version("mcp"),
        "playwright": importlib.metadata.version("playwright"),
        "expected_tools": sorted(TOOLS_LOCAL), "expected_export_tools": sorted(EXPORT_TOOLS),
        "requested_runs": args.repeat, "sources": sources, "development_only": any(x["dirty"] for x in sources.values()),
        "runs": [],
    }

    def save():
        temp = result_path.with_suffix(".tmp")
        temp.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        temp.replace(result_path)

    save()
    started = time.monotonic()
    try:
        # Guard against accidentally testing a previously installed MCP package.
        # Compare the exact server and every shipped Python module with the source.
        dist = importlib.metadata.distribution("chatautorun-mcp")
        installed_root = Path(dist.locate_file("mcp_contract")).resolve()
        source_root = mcp_root / "mcp_contract"
        for source in source_root.rglob("*.py"):
            if source.name.startswith("test_"):
                continue
            installed = installed_root / source.relative_to(source_root)
            if not installed.is_file() or source.read_bytes() != installed.read_bytes():
                raise RuntimeError(f"Installed MCP differs from candidate: {source.relative_to(source_root)}")
        run_step([sys.executable, "-m", "unittest", "discover", "-s", "mcp_contract", "-v"],
                 mcp_root, evidence / "contracts.log")
        cli_wait = run_step([sys.executable, "-m", "mcp_contract.qa_cli_wait"],
                            mcp_root, evidence / "cli-long-wait.log", timeout=60)
        if cli_wait.splitlines().count("MCP_CLI_LONG_WAIT_ALL_PASS") != 1:
            raise RuntimeError("Missing or duplicate real CLI long-wait PASS")
        result["cli_long_wait"] = "PASS"
        save()
        run_step([sys.executable, "tools/build_store.py"], sb11, evidence / "build.log")
        version = json.loads((sb11 / "manifest.json").read_text())["version"]
        package = sb11 / "dist" / f"turnrelay-chrome-v{version}.zip"
        result.update(sb11_version=version, package_sha256=hashlib.sha256(package.read_bytes()).hexdigest())
        save()
        def browser_step(script, log, env):
            verify_package(package, result["package_sha256"])
            timeout = browser_step_timeout(script)
            output = run_step([sys.executable, script], sb11, log, env=env, timeout=timeout)
            verify_package(package, result["package_sha256"])
            return output
        env = os.environ.copy()
        if not env.get("CHROMIUM_BIN"):
            with sync_playwright() as pw:
                env["CHROMIUM_BIN"] = pw.chromium.executable_path
        # The probe itself uses a disposable home, Chrome profile and host registration.
        # Each run gets a separate log; no failed run is retried or erased.
        for n in range(1, args.repeat + 1):
            receipt = {"run": n, "status": "RUNNING"}
            result["runs"].append(receipt)
            save()
            t = time.monotonic()
            try:
                output = browser_step("tests/mcp_native_browser_probe.py", evidence / f"native-{n}.log", env)
                receipt.update(**verify_probe_output(output, version))
                recovery = browser_step("tests/mcp_browser_recovery_e2e.py", evidence / f"recovery-{n}.log", env)
                receipt.update(recovery_checks=verify_recovery_output(recovery, version))
                capacity = browser_step("tests/mcp_browser_capacity_e2e.py", evidence / f"capacity-{n}.log", env)
                receipt.update(capacity_checks=verify_capacity_output(capacity, version))
                streaming = browser_step("tests/mcp_browser_streaming_e2e.py", evidence / f"streaming-{n}.log", env)
                receipt.update(streaming_checks=verify_streaming_output(streaming, version))
                capture = browser_step("tests/browser_capture_clone_e2e.py", evidence / f"capture-{n}.log", env)
                receipt.update(capture_checks=verify_capture_output(capture))
                persistent = browser_step("tests/browser_persistent_composer_e2e.py", evidence / f"persistent-{n}.log", env)
                receipt.update(persistent_checks=verify_persistent_composer_output(persistent))
                if {"mcp": source_identity(mcp_root), "sb11": source_identity(sb11)} != sources:
                    raise RuntimeError("Source changed during qualification")
                receipt["status"] = "PASS"
            except Exception:
                receipt["status"] = "FAIL"
                raise
            finally:
                receipt["elapsed_seconds"] = round(time.monotonic() - t, 3)
                save()
        result["status"] = "PASS"
    except BaseException:
        result["status"] = "FAIL"
        raise
    finally:
        result["elapsed_seconds"] = round(time.monotonic() - started, 3)
        save()
    print("MCP_DIGITAL_TWIN_ALL_PASS", version, args.repeat, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
