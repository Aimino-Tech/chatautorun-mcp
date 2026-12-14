"""Run exact MCP/SB11 qualifications locally without GitHub Actions credentials.

Uses only locally available commit objects; never fetches a private repository or
modifies either caller's working tree. Execute with Python 3.11+ on Linux.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from contextlib import contextmanager, ExitStack
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


def exact_commit(repo: Path, revision: str) -> str:
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("An immutable 40-character commit SHA is required")
    resolved = subprocess.check_output(
        ["git", "-C", str(repo), "rev-parse", "--verify", revision + "^{commit}"],
        text=True, stderr=subprocess.PIPE).strip()
    if resolved != revision:
        raise ValueError("Revision is not the exact requested commit")
    return resolved


@contextmanager
def detached_snapshot(repo: Path, revision: str, target: Path):
    exact_commit(repo, revision)
    subprocess.run(["git", "-C", str(repo), "worktree", "add", "--detach", str(target), revision], check=True)
    try:
        yield target
    finally:
        # Only the disposable checkout created above is removed; never the caller's checkout.
        subprocess.run(["git", "-C", str(repo), "worktree", "remove", "--force", str(target)], check=True)


@contextmanager
def exact_candidate_lock(mcp_ref: str, sb11_ref: str):
    """Allow only one local qualification for an exact pair of source commits."""
    # Keep module import and the cross-platform contract suite working on Windows.
    # The full local browser gate itself is Linux-only (checked by qualify_local).
    try:
        import fcntl
    except ImportError as exc:
        raise RuntimeError("The local MCP qualification lock requires Linux flock") from exc
    if not (re.fullmatch(r"[0-9a-f]{40}", mcp_ref)
            and re.fullmatch(r"[0-9a-f]{40}", sb11_ref)):
        raise ValueError("Exact commit IDs are required for the qualification lock")
    lock_dir = Path.home() / ".cache" / "aimino" / "mcp-twin-locks"
    lock_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(lock_dir, 0o700)
    key = hashlib.sha256(f"{mcp_ref}:{sb11_ref}".encode()).hexdigest()
    lock_path = lock_dir / f"{key}.lock"
    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
    acquired = False
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            acquired = True
        except BlockingIOError as exc:
            raise RuntimeError(
                f"Qualification already running for MCP {mcp_ref[:12]} + SB11 {sb11_ref[:12]}"
            ) from exc
        os.ftruncate(fd, 0)
        os.write(fd, f"pid={os.getpid()}\n".encode())
        yield
    finally:
        if acquired:
            fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


def logged(command, cwd: Path, path: Path):
    print("RUN", " ".join(map(str, command)), "->", path, flush=True)
    # Prevent a developer shell from substituting packages or interpreter settings.
    env = {k: v for k, v in os.environ.items()
           if k not in ("PYTHONPATH", "PYTHONHOME", "PYTHONOPTIMIZE", "VIRTUAL_ENV")}
    with path.open("x", encoding="utf-8") as log:
        subprocess.run(command, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)


def qualify_local(mcp_repo, sb11_repo, mcp_ref, sb11_ref, evidence, repetitions=1):
    mcp_repo, sb11_repo, evidence = (p.resolve() for p in (mcp_repo, sb11_repo, evidence))
    if sys.platform != "linux":
        raise ValueError("The complete native-browser twin currently requires Linux")
    if type(repetitions) is not int or repetitions not in (1, 3):
        raise ValueError("Repetitions must be 1 or 3")
    if mcp_repo == sb11_repo:
        raise ValueError("MCP and SB11 repositories must be different")
    exact_commit(mcp_repo, mcp_ref)
    exact_commit(sb11_repo, sb11_ref)
    # Lock by immutable source pair before claiming evidence or allocating Chromium.
    # This prevents duplicate full-browser runs launched by parallel agents.
    with exact_candidate_lock(mcp_ref, sb11_ref):
        # A previous failure's evidence is never overwritten.
        evidence.mkdir(parents=True, exist_ok=False)
        with tempfile.TemporaryDirectory(prefix="mcp-local-gate-") as temp, ExitStack() as stack:
            root = Path(temp)
            mcp = stack.enter_context(detached_snapshot(mcp_repo, mcp_ref, root / "mcp"))
            sb11 = stack.enter_context(detached_snapshot(sb11_repo, sb11_ref, root / "sb11"))
            logged([sys.executable, "-m", "venv", str(root / "venv")], root, evidence / "venv.log")
            python = str(root / "venv" / "bin" / "python")
            logged([python, "-m", "pip", "install", ".[qa]"], mcp, evidence / "install.log")
            # Playwright's own cache is reused; no user's browser profile is used.
            logged([python, "-m", "playwright", "install", "chromium"], mcp, evidence / "chromium.log")
            for n in range(1, repetitions + 1):
                logged([python, "-m", "mcp_contract.digital_twin", "--mcp-root", str(mcp),
                        "--sb11-root", str(sb11), "--repeat", "1", "--evidence-dir", str(evidence / f"mcp-twin-{n}")],
                       mcp, evidence / f"run-{n}.log")
            logged([python, "-m", "mcp_contract.qa_aggregate", "--root", str(evidence),
                    "--mcp-ref", mcp_ref, "--sb11-ref", sb11_ref, "--repetitions", str(repetitions),
                    "--output", str(evidence / "qualification.json")], mcp, evidence / "aggregate.log")
    qualification_path = evidence / "qualification.json"
    try:
        qualification = json.loads(qualification_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError("Aggregator did not produce valid qualification.json") from exc
    expected = {
        "status": "PASS",
        "mcp_revision": mcp_ref,
        "sb11_revision": sb11_ref,
        "requested_repetitions": repetitions,
    }
    if not isinstance(qualification, dict) or any(
        qualification.get(key) != value for key, value in expected.items()
    ):
        raise RuntimeError("Aggregator qualification does not PASS the exact requested commit pair and repetitions")
    print("MCP_LOCAL_GATE_PASS", qualification_path, flush=True)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mcp-root", type=Path, default=Path.cwd())
    p.add_argument("--sb11-root", type=Path, required=True)
    p.add_argument("--mcp-ref", required=True)
    p.add_argument("--sb11-ref", required=True)
    p.add_argument("--evidence-dir", type=Path, required=True)
    p.add_argument("--repetitions", type=int, choices=(1, 3), default=1)
    a = p.parse_args(argv)
    try:
        qualify_local(a.mcp_root, a.sb11_root, a.mcp_ref, a.sb11_ref, a.evidence_dir, a.repetitions)
    except (ValueError, OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"MCP_LOCAL_GATE_FAIL: {exc}; evidence: {a.evidence_dir}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
