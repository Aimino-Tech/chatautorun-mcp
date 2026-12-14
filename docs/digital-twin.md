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

Use Linux with Python 3.12, Git, OpenSSL and Playwright Chromium installed. Check out both private repositories and install the MCP candidate from its own checkout:

```bash
python -m pip install '.[qa]'
python -m playwright install chromium
python -m unittest discover -s mcp_contract -v
python -m mcp_contract.qa_cli_wait
chatautorun-twin \
  --sb11-root /path/to/sb11 \
  --mcp-root . \
  --repeat 3 \
  --evidence-dir artifacts/digital-twin/local-qualification
```

The evidence directory must not already exist. Keep it with the build logs; do not delete failed runs.

## GitHub Actions

The `digital-twin` job runs after the cross-platform MCP contract matrix on pushes, internal pull requests, manual dispatches and the nightly schedule. Because SB11 is a private repository, configure `SB11_REPO_TOKEN` in the MCP repository's Actions secrets. It must be a fine-grained, read-only token with **Contents: read** access to `Aimino-Tech/sb_011_chatgpt-tool-suite-hardened` only. The workflow deliberately fails with a clear message if this secret is absent; it must never silently skip the real companion test. Fork pull requests skip the private-repository job because GitHub does not expose secrets to forks.

Each MCP run executes the full MCP contract/CLI tests against the installed candidate and isolated browser integration phases, including the dedicated Persistent composer lifecycle. It intentionally tests the MCP integration boundary rather than duplicating every SB11-only feature suite. The workflow checks out MCP and SB11 as sibling directories so neither source identity is contaminated by the other checkout. Pushes, internal pull requests and manual runs execute one full qualification; the nightly schedule executes three independent one-run MCP/browser processes. Each repetition has its own profile, build, result receipt and log directory. A final aggregator checks the exact clean source revisions and validates the recorded log evidence before producing `qualification.json`. The workflow uploads the run receipts and raw logs even on failure. The Actions gate is green only when the hosted runner actually starts and completes the requested independent repetitions and the aggregate check.
