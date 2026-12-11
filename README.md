# ChatAutoRun MCP

**Stop being the human API between ChatGPT and your AI agent.**

Let Claude Desktop, Claude Code, Cursor, Codex and Gemini CLI talk directly to ChatGPT Web. Your agent sends the prompt, waits for the answer and puts the feedback to work. Use the ChatGPT plan you already have for writing, research and coding.

![Stop being the human API: replace manual copy-paste and waiting with direct agent-to-ChatGPT feedback loops, GitHub context and prompt queues.](assets/mcp-workflow.svg)

**Free · Open source · Local-first · No extra OpenAI API key**

[Let your agent set it up](#quickstart) · [See the workflows](#four-workflows-to-try) · [Download MCP](https://github.com/Aimino-Tech/chatautorun-mcp/releases/tag/v0.2.0-preview)

[![MIT License](https://img.shields.io/badge/license-MIT-10B981)](LICENSE) [![MCP](https://img.shields.io/badge/MCP-local%20stdio-3B82F6)](docs/clients.md) [![CI](https://github.com/Aimino-Tech/chatautorun-mcp/actions/workflows/mcp-ci.yml/badge.svg)](https://github.com/Aimino-Tech/chatautorun-mcp/actions/workflows/mcp-ci.yml)

## Two AI tools. One workflow.

You ask one AI to write or build something, send its output to ChatGPT for a second opinion, wait, copy the answer back, and tell your agent to continue. Then you do it all again.

ChatAutoRun handles that relay. Your agent can keep working through the feedback while you focus on the result.

- **Less copy-paste and waiting.** Send prompts, wait for the corresponding answers and retrieve them directly from your agent.
- **More value from your ChatGPT subscription.** Delegate suitable research and review tasks through ChatGPT Web instead of making additional OpenAI API calls.
- **A second perspective on your work.** Get feedback on drafts, plans, code and experiments. Your agent can act on it and request another review.

Connect authorized repositories through [ChatGPT's GitHub integration](https://help.openai.com/en/articles/11145903-connecting-github-to-chatgpt) when available. Your existing plan limits apply; your agent may have separate usage costs.

## Four workflows to try

### 01 / Writing & editing

Your agent drafts an article, proposal or report. ChatGPT critiques the argument and clarity; your agent revises the actual file and requests another editorial pass. No coding required.

> Draft an article from my notes. Ask ChatGPT to challenge the hook, structure and clarity. Revise the draft using its feedback and request a final review.

### 02 / Research, planning & batch queues

Instead of sending each question yourself, queue up to 10 ordered prompts in your ChatGPT conversation. Your agent gathers the answers and turns them into a usable research brief.

> Queue five research questions about our competitors: positioning, pricing, weaknesses, user complaints and opportunities. Wait for the answers, verify the sources and save a prioritized research brief.

![Writing and coding example workflows: draft, critique and revise; investigate, implement and test.](assets/mcp-use-cases.svg)

### 03 / Coding & architecture

Stuck on a bug that spans multiple files? Let ChatGPT investigate the authorized GitHub repository. Your coding agent implements the proposed fix and tests it locally.

> Ask ChatGPT to investigate the failing token-refresh test using our connected GitHub repo. Send the error log and what we tried, implement the proposed fix and run the tests.

### 04 / Code & PR reviews

Ask ChatGPT for a second opinion on changes before merging. Your agent verifies the findings, fixes confirmed issues and requests another review.

> Send my current diff to ChatGPT. Look for concrete bugs, race conditions and missing regression tests. Verify each finding, fix real issues and run a final check.

Your agent performs file edits, verification and follow-up decisions using its own tools. ChatAutoRun handles prompt delivery, waiting and answer retrieval.

## Works with your favorite AI tools

Claude Desktop · Claude Code · Cursor · Codex CLI · Gemini CLI · Cline · Roo Code · VS Code · OpenCode · any local stdio MCP client.

## Quickstart

**Let your agent install and configure ChatAutoRun.** Paste this into your local AI agent:

> Follow https://github.com/Aimino-Tech/chatautorun-mcp/blob/main/docs/AGENT_SETUP.md to install ChatAutoRun MCP, configure it for my MCP client and verify the connection to my approved ChatGPT tab.

[Manual installation](docs/quickstart.md) · [Client configurations](docs/clients.md) · [Release downloads](https://github.com/Aimino-Tech/chatautorun-mcp/releases)

Requires Python 3.11+, Chrome 120+, Windows or Linux, and the MCP-enabled Chrome companion. The live integration has been exercised internally; the public v0.2.0 package contains the Python server only. See the [installation guide](docs/quickstart.md) for companion requirements.

## You stay in control

- Local bridge: no Aimino cloud relay or additional OpenAI API key.
- Explicit approval of the selected saved ChatGPT conversation.
- No session-token or cookie extraction.
- MIT-licensed source you can inspect.

<details>
<summary>Technical details, tool reference and compatibility</summary>

Any local stdio MCP client can use the server. Remote HTTP and macOS native-host support are not qualified in this release.

The server returns correlated rendered assistant text, not authenticated API responses. Navigation, closure or disconnection revokes new requests; previously queued jobs may continue. Your MCP client may forward data to its own model provider. Use the same request ID to reconcile uncertain delivery before retrying.

[Tool reference](docs/usage.md) · [Security](SECURITY.md) · [Privacy](PRIVACY.md) · [Release checks](docs/release.md). Applicable [OpenAI terms](https://openai.com/policies/terms-of-use/) and usage limits apply.

</details>

## Open source

[MIT License](LICENSE) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md)

For browser-only prompt queueing and repeat, see [ChatAutoRun OSS](https://github.com/Aimino-Tech/chatautorun-oss).

Built by [Aimino](https://aimino.de/). Independent of OpenAI.

