# Contributing to ChatAutoRun MCP

Report reproducible problems in [GitHub Issues](https://github.com/Aimino-Tech/chatautorun-mcp/issues). Include OS, Python, MCP client, browser/companion version and sanitized steps. Never include conversation exports, tokens, runtime keys or personal data. Report security issues privately as described in [SECURITY.md](SECURITY.md).

## Develop and test

Create a virtual environment using Python 3.11+ and run:

```sh
python -m pip install .
python -m unittest discover -s mcp_contract -v
```

Submit focused pull requests with regression tests, preserve client neutrality and explicit browser authorization, and document compatibility limitations. Synthetic tests are not a substitute for live browser acceptance. See [release checks](docs/release.md).

By contributing, you agree that your contributions are licensed under the project's MIT license. Follow the [code of conduct](CODE_OF_CONDUCT.md).

## Full native Digital Twin gate

The contract suite is not sufficient to qualify an MCP release. For the full
functional gate, use the existing companion Digital Twin checkout (SB11) and
an isolated Linux Python environment:

```sh
python -m pip install . 'playwright==1.58.0'
python -m playwright install --with-deps chromium
python -m mcp_contract.digital_twin --sb11-root /path/to/companion --repeat 3
```

This command runs the candidate's existing contract tests, builds the exact
companion ZIP, starts the actual MCP stdio server, real native host and
Chromium, and tests every advertised local tool against the companion's
canonical provider fixture. Missing checkout, missing coverage or failed
repetition is a failure, never a skipped green gate. Receipts and logs are
written to `artifacts/mcp-twin/`. The companion integration CI runs this
same gate using an explicitly selected MCP commit. Its private checkout is
not required for the public contract-only CI; keep private source and
credentials out of public jobs.

The full gate additionally verifies the opt-in export catalog and performs
real native fault cases (parallel idempotency, invalid repeat boundaries,
maximum batch size, partial batch failure, foreign actor rejection, exact
historical response with no live mutation). CLI tests use isolated
installation and diagnostics subprocesses on Linux. Use a fresh venv with
all dependencies installed locally, not inherited user-site dependencies.
Evidence directories are unique by default and cannot overwrite a prior
receipt. The current native browser test supports Linux, not Windows/Dots.


### Required developer checks

Run the fast suite from the MCP checkout before committing any change:
```sh
python -m unittest discover -s mcp_contract -v
```
For a full development run use the native Digital Twin command above.
The full gate additionally checks a real 31-second CLI wait, native-host
reconnection, browser restart, 100 queued jobs, exact large Unicode
answers, and delayed/streaming responses. Never substitute the legacy
Unix-socket unit/integration suite for the actual Chrome native transport.

For release, the companion CI runs three separate clean-checkout jobs and
validates their artifacts using `python -m mcp_contract.qa_aggregate`.
The aggregator requires three distinct run IDs, matching exact source
revisions, build hash, dependency versions and complete stage logs.
A local `--allow-dirty` run is development evidence only.


### Direct MCP-folder QA entry point

From an isolated Linux virtual environment in the MCP checkout:

```sh
python -m pip install '.[qa]'
python -m playwright install --with-deps chromium
chatautorun-twin --sb11-root /path/to/companion --repeat 3
```

This is the same strict runner as `python -m mcp_contract.digital_twin`.
The companion source remains mandatory; no production browser profile is used.
The QA extra is optional and is not installed for ordinary MCP users.
