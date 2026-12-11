# ChatAutoRun MCP

**Let Claude Code, Cursor, Codex & Gemini CLI talk directly to ChatGPT Web.**

Save your coding allowance for building. Use your existing ChatGPT subscription and GitHub integration for debugging, cross-model code reviews and iterative work. Your agent asks, waits for the answer and acts on it automatically. No manual copy-paste or extra OpenAI API key.

![ChatAutoRun MCP: use your existing ChatGPT subscription, get GitHub-aware feedback and automate the back-and-forth with your coding agent.](assets/mcp-workflow.svg)

[![MIT License](https://img.shields.io/badge/license-MIT-10B981)](LICENSE) [![MCP](https://img.shields.io/badge/MCP-local%20stdio-3B82F6)](docs/clients.md) [![CI](https://github.com/Aimino-Tech/chatautorun-mcp/actions/workflows/mcp-ci.yml/badge.svg)](https://github.com/Aimino-Tech/chatautorun-mcp/actions/workflows/mcp-ci.yml)

**Claude Code · Cursor · Codex · Gemini CLI · Cline · VS Code · any local stdio MCP client**

[Download MCP](https://github.com/Aimino-Tech/chatautorun-mcp/releases/tag/v0.2.0-preview) · [Let your agent set it up](#quickstart) · [Explore workflows](#four-workflows-to-try)

## Stop being the human API between ChatGPT and your agent harness.

Already paying for ChatGPT and a coding agent? Architecture debates, code reviews and repeated editorial passes can consume your coding agent's allowance. Delegate suitable reasoning tasks to ChatGPT Web using your existing account. ChatAutoRun requires no additional OpenAI API key or paid relay.

Your agent has a question for ChatGPT. You copy it into the browser, wait for the reply, paste it back into your harness and tell the agent to continue. Then you do it all again. ChatAutoRun replaces that manual relay: your agent sends the prompt, waits for the answer and retrieves it directly.

Connect your GitHub repository through [ChatGPT's GitHub integration](https://help.openai.com/en/articles/11145903-connecting-github-to-chatgpt) for authorized repository context. Your coding agent can act on the feedback using its own editing and test tools.

ChatGPT and coding-agent usage limits still apply; savings depend on your plans and workload. GitHub integration availability varies.

## Four workflows to try

### 01 / Deep coding & architecture

Stuck on a bug that spans multiple files? Let ChatGPT investigate the authorized repository, then have your coding agent implement and test the proposed fix.

> Ask ChatGPT to investigate the failing token-refresh test using our GitHub repo. Send the failure and what we tried, implement the suggested fix, run tests and report the results back.

### 02 / Cross-model code & PR reviews

Get a different model's perspective before merging. Ask for concrete issues, verify the findings against the actual code and repair the confirmed bugs.

> Send my current diff to ChatGPT. Look for race conditions, security issues and missing regression tests. Verify each finding, fix confirmed issues and request a final review.

### 03 / Iterative writing, specs & RFCs

Let your agent draft the file, have ChatGPT critique it, and revise the actual document. Repeat with feedback until your stated quality criteria are met.

> Draft docs/RFC-auth.md, ask ChatGPT for a critical review of clarity and missing requirements, revise the file, then request one more editorial pass.

### 04 / 10-step prompt queues & iterative experiments

Queue up to 10 ordered prompts for audits, test design, research or documentation. For adaptive tasks, your agent can decide on the next prompt after each answer.

> Queue an audit of auth, billing, webhooks, migrations and API. Wait for the results and compile a prioritized AUDIT.md with concrete next actions.

Your agent performs edits and runs tests. ChatAutoRun handles prompt delivery, waiting and answer retrieval.

## Quickstart

**Let your agent install and configure ChatAutoRun.** Paste this into your coding agent:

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
