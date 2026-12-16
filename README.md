<h1 align="center">ChatAutoRun MCP</h1>

<p align="center">
  Let your AI agent talk to supported browser conversations, wait for replies and act on feedback.<br>
  <strong>Batch image generation and multi-step workflows from your agent.</strong><br>
  Use your existing ChatGPT plan. No copy-paste. No extra OpenAI API key.<br>
  The matching development companion targets ChatGPT, Dots, Muse and Gemini Agent; MCP clients include Claude, Cursor, Codex and Gemini CLI.
</p>

<p align="center">
  <a href="#quickstart"><img alt="Set up with your agent" src="https://img.shields.io/badge/Set%20up%20with%20your%20agent-0F766E?style=for-the-badge"></a>&nbsp;
  <a href="docs/clients.md"><img alt="Compatible clients" src="https://img.shields.io/badge/Compatible%20clients-334155?style=for-the-badge"></a>&nbsp;
  <a href="https://github.com/Aimino-Tech/chatautorun-mcp/releases"><img alt="Server preview" src="https://img.shields.io/badge/Server%20preview-334155?style=for-the-badge"></a>
</p>

<p align="center">
  <img src="assets/mcp-workflow.svg" alt="An AI agent uses ChatAutoRun MCP to queue image prompts and repeat jobs in ChatGPT Web, producing an image batch." width="100%">
</p>

<h2 align="center">Try it</h2>

<p align="center">Tell your agent to use ChatAutoRun:</p>

<table width="100%">
  <tr>
    <td width="50%" valign="top"><strong>Writing</strong><br>Ask ChatGPT to critique my draft, then revise it.</td>
    <td width="50%" valign="top"><strong>Research</strong><br>Queue 10 research prompts, verify sources and summarize findings.</td>
  </tr>
  <tr>
    <td width="50%" valign="top"><strong>Coding</strong><br>Investigate this bug with <a href="https://help.openai.com/en/articles/11145903-connecting-github-to-chatgpt">GitHub context</a>, implement and test the fix.</td>
    <td width="50%" valign="top"><strong>Code review</strong><br>Ask ChatGPT to review my diff, verify findings and fix confirmed bugs.</td>
  </tr>
  <tr>
    <td colspan="2"><strong>Batch image generation</strong><br>Queue up to 10 image prompts per batch, with up to 50 total runs per waiting prompt. ChatGPT Web generates the images; your agent orchestrates the workflow.</td>
  </tr>
</table>

<p align="center"><a href="docs/workflows.md">More workflows</a></p>

<h2 align="center">Quickstart</h2>

<p align="center">Paste into your AI agent:</p>

```text
Install ChatAutoRun MCP:
https://github.com/Aimino-Tech/chatautorun-mcp/blob/main/docs/AGENT_SETUP.md
Verify the connection to my approved ChatGPT tab.
```

<p align="center">
  Windows/Linux · Chrome · <a href="docs/quickstart.md">Matching companion required; public release pending</a><br>
  <a href="docs/quickstart.md">Manual setup</a> · <a href="docs/usage.md">MCP tools</a> · <a href="SECURITY.md">Security</a>
</p>

---

<p align="center">
  <a href="LICENSE">MIT</a> · <a href="PRIVACY.md">Privacy</a> · <a href="CONTRIBUTING.md">Contribute</a> · <a href="https://github.com/Aimino-Tech/chatautorun-mcp/issues">Issues</a> · <a href="https://aimino.de/">Aimino</a>
</p>

## Quality and Digital Twin

The primary CI gate is the real MCP ↔ SB11 Chromium Digital Twin on IONOS Woodpecker: one exact-pair qualification per pull request/main push and three independent runs on the configured nightly cron. It uses isolated browser profiles, the real native host and MCP transport, and preserves machine-verifiable receipts and logs. See [docs/digital-twin.md](docs/digital-twin.md) for coverage, local execution, Woodpecker setup and evidence rules. GitHub Actions remains a manual fallback only.
