# MCP ↔ SB11 Digital Twin

The MCP Digital Twin is an executable integration gate, not a mock-only unit-test label. It checks the installed MCP candidate against the actual SB11 source checkout and a disposable Chromium profile. It does not sign in to ChatGPT, touch a user's browser profile, or send prompts to a live account.

## What the gate runs

1. **MCP contracts:** the full unittest suite against the candidate source and installed package.
2. **Real CLI transport:** an end-to-end native-host long-wait regression.
3. **Reproducible extension build:** builds the SB11 package and records its SHA-256; every browser phase verifies that the package has not changed.
4. **Native MCP/browser integration:** exact tool and export-tool coverage, authenticated native messaging, queue operations, correlated response retrieval, fault cases and multi-chat scenarios.
5. **Recovery:** browser/host reconnect and interrupted-work recovery.
6. **Capacity:** queue limits, concurrent work and bounded resource behaviour.
7. **Streaming:** incremental and terminal response delivery.
8. **Capture-clone regression:** verifies that provider toolbar re-renders cannot leave duplicate or inert “Send later” controls.
9. **Persistent composer regression:** verifies the actual Persistent mode control, bounded lifecycle, pause/resume/cancel, verbatim first capture, conflict with ordinary Goal and narrow-layout/route restrictions.

Every repetition gets unique logs and a unique run ID. A failure is preserved and never overwritten by a retry. The runner refuses dirty source checkouts unless `--allow-dirty` is explicitly supplied for development. The three-run aggregator verifies exact commits, clean source identities, build digests, tool coverage, unique run IDs and the contents of every log; a green summary cannot be manufactured from missing markers or copied receipts.

## Fast MCP-owned transport twin (no private checkout)

`python -m unittest mcp_contract.test_stdio_native_twin -v` launches the actual
MCP SDK stdio server and authenticated native host as isolated processes. Only
the browser peer is synthetic. The test discovers the full MCP tool catalog,
rejects an otherwise valid request carrying an identity override for every
advertised tool, verifies that no invalid call reaches the native peer, then
checks a successful round trip. A second test submits concurrent requests
through one MCP session and rejects a deliberately misbound conversation reply
without corrupting the other response. This is included in normal unittest
discovery on Linux and Windows; no private SB11 token or Chromium is needed.
It is not a substitute for the actual companion browser qualification.

## Run locally

Use Linux with Python 3.12, Git, OpenSSL and Chromium system libraries. With both repositories already available locally, run the launcher from the MCP checkout (no GitHub token required):

```bash
python -m mcp_contract.qa_local_gate \
  --mcp-root /path/to/mcp \
  --sb11-root /path/to/sb11 \
  --mcp-ref <exact-40-character-mcp-commit> \
  --sb11-ref <exact-40-character-sb11-commit> \
  --evidence-dir /path/to/unique-evidence \
  --repetitions 1
```

Use `--repetitions 3` for the nightly qualification. The launcher acquires a host-local lock for the exact MCP/SB11 commit pair before allocating evidence or launching Chromium, so parallel agents cannot duplicate the same qualification. It creates disposable detached worktrees of both pinned commits and a fresh Python virtual environment, installs the exact MCP candidate and Playwright Chromium, runs the existing full qualification separately for each repetition and invokes the same evidence aggregator as CI. It never checks out another branch in a developer's working tree, fetches private repositories or touches a live browser profile. A failed stage aborts the gate and preserves its logs. Reusing an existing evidence directory is rejected. Only exit code zero with `qualification.json` is a qualified result; a browser marker or a partial log is not enough. Keep all receipts and logs, including failures.

For debugging a single phase, the existing `chatautorun-twin --sb11-root ... --mcp-root ... --repeat 1 --evidence-dir ...` command remains available after installing `.[qa]` into an isolated environment. This lower-level command is not the local aggregate gate.

## CI and recurring qualification

The cross-platform MCP contract matrix remains on the existing GitHub Actions workflow. The full cross-repository Chromium Digital Twin is **manual-dispatch only** in GitHub Actions so it does not consume hosted runner minutes on every push, pull request or nightly schedule. A manual run can select one or three independent repetitions. Because SB11 is a private repository, that optional hosted run requires `SB11_REPO_TOKEN` in the MCP repository's Actions secrets: a fine-grained token with **Contents: read** access to `Aimino-Tech/sb_011_chatgpt-tool-suite-hardened` only. The workflow fails clearly if the secret is absent; it must never silently substitute mocks or report a skipped companion test as PASS.

For recurring qualification, use the same repository-owned `qa_local_gate` on a machine that already has both repositories checked out, or invoke that command from the team's Woodpecker runner once its repository connection and read-only SB11 checkout access are configured. This avoids GitHub-hosted Chromium minutes and does not require a GitHub token for the local gate. The recommended nightly command uses `--repetitions 3`; the host-local commit-pair lock prevents duplicate concurrent runs.

Each qualification runs the full MCP contract/CLI tests against the installed candidate and isolated browser integration phases, including the dedicated Persistent composer lifecycle. It tests the MCP integration boundary rather than duplicating every SB11-only feature suite. Each repetition gets its own profile, build, result receipt and log directory. The aggregator verifies exact clean source revisions, build digests, tool coverage, unique run IDs and recorded log evidence before producing `qualification.json`. Only a zero exit code plus a valid aggregate receipt is a qualification PASS.
