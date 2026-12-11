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
