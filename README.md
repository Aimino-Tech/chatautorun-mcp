<div align="center">

# ChatAutoRun MCP

**Your AI agent. Your ChatGPT subscription. Working together.**

Give Claude Code, Cursor, Codex, Gemini CLI and any local MCP agent access to your existing ChatGPT Web conversation. Use ChatGPT's GitHub integration to reason about your code, review changes and tackle difficult problems together.

[![MIT License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE) [![MCP](https://img.shields.io/badge/MCP-local%20stdio-168b80)](docs/clients.md) [![CI](https://github.com/Aimino-Tech/chatautorun-mcp/actions/workflows/mcp-ci.yml/badge.svg)](https://github.com/Aimino-Tech/chatautorun-mcp/actions/workflows/mcp-ci.yml)

[Download Python preview](https://github.com/Aimino-Tech/chatautorun-mcp/releases/tag/v0.2.0-preview) · [Use cases](#what-can-you-do-with-it) · [Setup](#quickstart)

</div>

![ChatAutoRun MCP: make more of your existing ChatGPT subscription, give your agent GitHub-aware reasoning, and automate the review and refinement loop. Conceptual workflow.](assets/mcp-workflow.svg)

> **Preview availability:** Python packages are public; the compatible Chrome companion is pending. The graphic shows an example workflow, not a recorded test.

## Why connect your agent to ChatGPT Web?

- **Make your subscription work harder.** Delegate suitable reasoning and review tasks to the ChatGPT access you already pay for. ChatAutoRun itself is free and does not require an additional OpenAI API key.
- **Bring your repository into the conversation.** With ChatGPT's optional [GitHub integration](https://help.openai.com/en/articles/11145903-connecting-github-to-chatgpt), ask questions about authorized repository code without manually pasting every relevant file.
- **Keep the feedback loop moving.** Your agent can ask ChatGPT, apply the answer, run tests and return with the results. Less manual copy-paste between tools.

ChatGPT plan and model limits still apply. Your agent may have separate usage costs.

## What can you do with it?

### 01 / Solve difficult coding problems

When a coding agent gets stuck on a bug, ask ChatGPT to investigate the broader repository context. Your agent applies the proposed fix and verifies it locally.

> “Ask ChatGPT to investigate why our authentication tests fail. Implement the fix, run the tests and send back the results.”

### 02 / Get a second opinion before merging

Have ChatGPT review your diff for overlooked edge cases, race conditions and missing tests. Ask your agent to verify the findings, fix confirmed issues and request another review.

> “Send my current diff to ChatGPT for a code review. Fix confirmed issues and run the relevant tests before asking for a second pass.”

### 03 / Write, edit and refine

Use ChatGPT as an editor for a README, technical spec, article or report. Your agent updates the actual file and brings the next draft back for critique.

> “Ask ChatGPT to review SPEC.md for missing requirements. Apply the useful feedback and repeat the editorial pass.”

### 04 / Run multi-step tasks and prompt queues

Prepare up to ten ordered prompts in one batch: audit modules, generate test cases, research alternatives or work through a checklist. For adaptive tasks, your agent can use each reply to decide what to ask next.

> “Queue a review of these six modules, then summarize the findings and prioritize fixes.”

![Example workflows showing debugging, reviews, editing and iterative research.](assets/mcp-use-cases.svg)

These workflows use your agent's own editing and execution tools. ChatAutoRun sends prompts to the approved conversation and returns correlated answers.

## Works with any local MCP client

Claude Code · Cursor · Codex CLI · Gemini CLI · VS Code / GitHub Copilot · Claude Desktop · Cline · Roo Code · OpenCode · custom agents.

Standard local stdio MCP. [Configuration examples](docs/clients.md).

## Quickstart

Python 3.11+ · Chrome 120+ · Windows or Linux · Matching MCP-enabled Chrome companion (pending public release)

[Download Python preview](https://github.com/Aimino-Tech/chatautorun-mcp/releases/tag/v0.2.0-preview) · [Installation guide](docs/quickstart.md) · [Client configuration](docs/clients.md)

<details>
<summary><strong>Setup instructions for developers and AI agents</strong></summary>

#### 1. Install the local MCP server

Requirements: Python 3.11+ (3.12 recommended), Chrome 120+, an active computer and your own ChatGPT access.

From source:

```sh
git clone https://github.com/Aimino-Tech/chatautorun-mcp.git
cd chatautorun-mcp
python -m venv .venv
```

Linux:

```sh
.venv/bin/python -m pip install .
.venv/bin/chatautorun-install
```

Windows (PowerShell):

```powershell
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\chatautorun-install.exe
```

The current source installer registers the native host and prints generic MCP configuration with absolute paths. The current main branch provides branded CLI commands. The downloadable v0.2.0 preview uses the older sb11-install and sb11-mcp commands and legacy configuration output. [Release assets and checksums](https://github.com/Aimino-Tech/chatautorun-mcp/releases/tag/v0.2.0-preview) are available.

#### 2. Connect your MCP client

For clients using standard mcpServers JSON, merge the printed entry into your existing configuration:

```json
{
  "mcpServers": {
    "chatautorun": {
      "command": "/absolute/path/to/.venv/bin/chatautorun-mcp",
      "args": []
    }
  }
}
```

On Windows use the absolute path to chatautorun-mcp.exe in the virtual environment. Preserve the generated runtime/actor arguments if you use a custom binding. See [Claude, Cursor, Codex, VS Code, Gemini CLI and other clients](docs/clients.md).

#### 3. Connect ChatGPT Web (requires compatible companion)

Once a matching, qualified MCP-enabled Chrome companion is available, install it, open a saved ChatGPT conversation and explicitly approve control. Use get_status to verify the selected conversation and response-capture availability.

The current publicly listed browser-only extension is not a verified MCP companion. Do not treat successful server installation as proof of browser connectivity.

#### 4. Delegate your first prompt

Ask your MCP client to call get_status, then send_and_get_response with the approved conversation ID and a fresh request ID:

```json
{
  "conversation_id": "ID_FROM_GET_STATUS",
  "prompt": "Reply with MCP WORKS only",
  "request_id": "demo-001",
  "timeout_seconds": 90
}
```

Expected with a working companion: one visible submitted prompt and the corresponding answer. Use the same request ID and exact prompt to reconcile uncertain delivery. Do not automatically resend.

</details>

<details>
<summary><strong>MCP tools, security and technical limitations</strong></summary>

### MCP tools

| Tool | Purpose |
| --- | --- |
| get_status | Check connection and response-capture capability |
| submit_prompt / submit_batch | Submit one prompt or an ordered batch |
| send_and_get_response | Submit once and retrieve correlated rendered text |
| get_result / list_jobs | Retrieve job results and metadata |
| cancel_job | Cancel an unclaimed job |
| wait_for_job / wait_for_completion | Wait for progress or observed completion |

See the [complete tool reference](docs/usage.md), [native host setup](mcp_contract/local/README.md) and [security model](SECURITY.md).

### Privacy and limitations

Only the explicitly approved saved conversation is controllable. Navigation, closure or disconnection revokes new requests; already queued jobs may continue. Answers are DOM captures correlated to submitted jobs, not provider-authenticated API responses. Arbitrary live conversation history and session-token extraction are not supported. An optional offline export reader is documented separately.

Your MCP client may forward prompts or answers to its configured model provider. Normal ChatGPT limits and applicable [OpenAI terms](https://openai.com/policies/terms-of-use/) apply. See [privacy](PRIVACY.md), [security](SECURITY.md) and [release readiness](docs/release.md).

Windows and Linux are documented native-host targets. macOS is not qualified. Remote HTTP transport is not provided. PyPI and official MCP Registry availability are not confirmed.

</details>

## Free, open source and local-first

MIT licensed. The bridge runs locally and accesses only the explicitly approved conversation. ChatGPT and your agent remain separate services. See [Privacy](PRIVACY.md), [Security](SECURITY.md), [Contributing](CONTRIBUTING.md) and [Changelog](CHANGELOG.md). Follow applicable [OpenAI terms](https://openai.com/policies/terms-of-use/).

**Want to automate prompts directly in ChatGPT?** [ChatAutoRun OSS](https://github.com/Aimino-Tech/chatautorun-oss) adds queue and repeat to ChatGPT Web. [Chrome extension](https://chromewebstore.google.com/detail/chatautorun-v19-dev-previ/mdfnoonpnelemjfahmdoalpikfjdlgpc) · [Browser-only demo](https://www.youtube.com/watch?v=uFbHvf8xSAM).

Built by [Aimino](https://aimino.de/). Independent of OpenAI.
