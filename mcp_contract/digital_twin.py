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

from mcp_contract.local.suite import TOOLS_LOCAL


def run_step(command, cwd, evidence, *, env=None, timeout=600):
    print("RUN", " ".join(map(str, command)), flush=True)
    with evidence.open("w", encoding="utf-8") as log:
        proc = subprocess.Popen(command, cwd=cwd, env=env, stdout=log,
                                stderr=subprocess.STDOUT, text=True, start_new_session=True)
        try:
            rc = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
            raise RuntimeError(f"Step timed out; see {evidence}")
    contents = evidence.read_text(encoding="utf-8", errors="replace")
    print(contents, end="", flush=True)
    if rc:
        raise RuntimeError(f"Step exited {rc}; see {evidence}")
    return contents


def git_head(root):
    return subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
    ).strip()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sb11-root", required=True, type=Path,
                        help="Checkout containing the existing SB11 Digital Twin")
    parser.add_argument("--mcp-root", type=Path, default=Path.cwd(),
                        help="Source checkout of the installed MCP candidate")
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--evidence-dir", type=Path, default=Path("artifacts/mcp-twin"))
    args = parser.parse_args(argv)
    sb11, mcp_root = args.sb11_root.resolve(), args.mcp_root.resolve()
    evidence = args.evidence_dir.resolve()
    if not 1 <= args.repeat <= 20:
        parser.error("--repeat must be 1..20")
    required = (sb11 / "tests/mcp_native_browser_probe.py",
                sb11 / "tests/fixtures/chatgpt-queue.html",
                sb11 / "tools/build_store.py",
                mcp_root / "mcp_contract/local/server.py")
    if not all(p.is_file() for p in required):
        parser.error("Both actual source checkouts and the canonical twin are required")
    if sys.platform != "linux":
        parser.error("The native Chromium twin currently supports Linux")
    from playwright.sync_api import sync_playwright
    evidence.mkdir(parents=True, exist_ok=True)
    result_path = evidence / "result.json"
    result = {
        "status": "RUNNING", "mcp_revision": git_head(mcp_root),
        "sb11_revision": git_head(sb11),
        "mcp_version": importlib.metadata.version("sb11-local-mcp"),
        "mcp_sdk": importlib.metadata.version("mcp"),
        "playwright": importlib.metadata.version("playwright"),
        "expected_tools": sorted(TOOLS_LOCAL), "requested_runs": args.repeat,
        "runs": [],
    }

    def save():
        result_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    save()
    started = time.monotonic()
    try:
        # Guard against accidentally testing a previously installed MCP package.
        # Compare the exact server and every shipped Python module with the source.
        dist = importlib.metadata.distribution("sb11-local-mcp")
        installed_root = Path(dist.locate_file("mcp_contract")).resolve()
        source_root = mcp_root / "mcp_contract"
        for source in source_root.rglob("*.py"):
            if source.name.startswith("test_") or source.name == "digital_twin.py":
                continue
            installed = installed_root / source.relative_to(source_root)
            if not installed.is_file() or source.read_bytes() != installed.read_bytes():
                raise RuntimeError(f"Installed MCP differs from candidate: {source.relative_to(source_root)}")
        run_step([sys.executable, "-m", "unittest", "discover", "-s", "mcp_contract", "-v"],
                 mcp_root, evidence / "contracts.log")
        run_step([sys.executable, "tools/build_store.py"], sb11, evidence / "build.log")
        version = json.loads((sb11 / "manifest.json").read_text())["version"]
        package = sb11 / "dist" / f"turnrelay-chrome-v{version}.zip"
        result.update(sb11_version=version, package_sha256=hashlib.sha256(package.read_bytes()).hexdigest())
        save()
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
                output = run_step([sys.executable, "tests/mcp_native_browser_probe.py"],
                                  sb11, evidence / f"native-{n}.log", env=env)
                markers = re.findall(r"^MCP_TOOL_COVERAGE (.+)$", output, re.M)
                if len(markers) != 1 or set(json.loads(markers[0])) != TOOLS_LOCAL:
                    raise RuntimeError("Missing or incomplete actual MCP tool coverage")
                if output.splitlines().count(f"MCP_NATIVE_BROWSER_ALL_PASS {version}") != 1:
                    raise RuntimeError("No exact-version terminal PASS")
                receipt.update(status="PASS", checks=len(re.findall(r"^PASS ", output, re.M)),
                               tools=json.loads(markers[0]))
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
