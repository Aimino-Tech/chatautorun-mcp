## CI and recurring qualification

The primary automatic gate is `.woodpecker/mcp-digital-twin.yaml` on IONOS Woodpecker. The MCP repository is enabled there as `Aimino-Tech/chatautorun-mcp` (repository ID 16). The gate runs one exact-pair qualification for pull requests and pushes to `main`; manual runs are also supported. The dedicated nightly cron runs three independent full repetitions. This is the same repository-owned `qa_local_gate` used locally and does not rely on GitHub-hosted browser runners or paid GitHub Actions minutes.

### Private SB11 access

SB11 is a private repository. Use a **read-only GitHub deploy key**, not a broad personal access token:

1. Add an ED25519 deploy key to `Aimino-Tech/sb_011_chatgpt-tool-suite-hardened` with title `Woodpecker MCP Digital Twin (read-only)`. Leave write access disabled.
2. Store the matching private key as the Woodpecker **repository-level** secret `sb11_deploy_key`.
3. Scope the secret to `pull_request, push, manual, cron` events. The pipeline fails closed if the secret is missing; it never substitutes mocks or reports a skipped companion as PASS.
4. The pipeline pins GitHub's published ED25519 SSH host key and removes the temporary private-key file immediately after the companion checkout.

Until SB11 PR #110 is merged, the pipeline defaults `SB11_REF` to `qa/mcp-recovery-e2e-bounded-20261214-v2`, which contains the bounded browser-recovery assertion. After that PR is merged, set the Woodpecker repository variable `SB11_REF=main`. Manual runs default to one repetition; set `MCP_TWIN_REPETITIONS=3` for an explicit stability qualification. The nightly event always runs three repetitions.

### Runner security and evidence

The step uses only the `pool=cpu` IONOS agent. The repository remains fork-approval-gated. It does **not** request trusted network access, privileged security mode or host-volume access. The current IONOS agent is configured for one concurrent workflow; the step also uses an exact MCP/SB11-pair lock. This avoids sharing a host cache volume with public pull-request code.

Woodpecker retains the build log. On completion, the pipeline prints the machine-readable `qualification.json` receipt and bounded tails of every phase log into that build log. The complete three-run local qualification and raw logs are preserved on Tam-PC at `/mnt/work/repos/Operation/artifacts/mcp-digital-twin-638c52-a9abc-20261214-3x/`.

The `mcp-digital-twin-nightly` cron has been created for `main` at **23:30 Europe/Berlin** and is deliberately **disabled** until the read-only deploy key is installed and the first remote PR qualification is green. Enable it only after that gate succeeds.

GitHub Actions is retained only as a **manual fallback** for the cross-platform Ubuntu/Windows contract matrix and optional hosted Digital Twin. Its automatic push and pull-request triggers are disabled so the full test suite is not duplicated and automatic qualification uses the self-hosted Woodpecker runner instead. The manual GitHub Digital Twin additionally requires `SB11_REPO_TOKEN` in Actions secrets.

Each full qualification runs the MCP contract/CLI tests against the installed candidate and isolated browser integration phases, including the dedicated Persistent composer lifecycle. It tests the MCP integration boundary rather than duplicating every SB11-only feature suite. Each repetition gets its own profile, build, result receipt and log directory. The aggregator verifies exact clean source revisions, build digests, tool coverage, unique run IDs and recorded log evidence before producing `qualification.json`. Only a zero exit code plus a valid aggregate receipt is a qualification PASS.
