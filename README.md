# ChatAutoRun MCP – ChatGPT Web for Coding & AI Agents

## Let your AI agent work with ChatGPT.

**Make more of the ChatGPT access you already have.**

Use ChatGPT Web as a second reasoning partner for coding, code review, writing and iterative problem solving. Your AI agent delegates tasks to your existing ChatGPT conversation, retrieves the answers and acts on the feedback.

Connect your GitHub repositories to ChatGPT for project-aware assistance. Let your agent handle the back-and-forth.

[![MIT license](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE) [![MCP contract tests](https://github.com/Aimino-Tech/chatautorun-mcp/actions/workflows/mcp-ci.yml/badge.svg)](https://github.com/Aimino-Tech/chatautorun-mcp/actions/workflows/mcp-ci.yml) [![Release](https://img.shields.io/github/v/release/Aimino-Tech/chatautorun-mcp?include_prereleases)](https://github.com/Aimino-Tech/chatautorun-mcp/releases) [![Python](https://img.shields.io/badge/Python-3.11%2B-blue)](https://www.python.org/)

Free · Open source · Local-first · Any local stdio MCP client

[Download Python preview](https://github.com/Aimino-Tech/chatautorun-mcp/releases/tag/v0.2.0-preview) · [Use cases](#recommended-use-cases) · [Installation](#quickstart)

> **Developer preview:** Python packages are available. The matching public Chrome companion is still pending; the complete browser workflow is not yet publicly installable.

![ChatAutoRun MCP: an AI agent implements and tests changes while ChatGPT Web reasons over an existing conversation with optional GitHub context.](assets/mcp-workflow.svg)

## Why use it?

| Make your ChatGPT plan work harder | Give your agent a second perspective | Stop copying answers between tools |
| :--- | :--- | :--- |
| Delegate suitable tasks to the ChatGPT Web access you already have. The bridge needs no separate API key or per-token payment. | Connect authorized GitHub repositories in ChatGPT for code-aware reasoning. Keep your project conversation across iterations. | Your agent can ask, retrieve the answer, implement a change, test it and send the results back for another pass. |

ChatGPT's everyday chat allowances make it attractive for repeated reasoning tasks. Actual limits depend on your plan and model; your agent may have separate costs. [GitHub integration](https://help.openai.com/en/articles/11145903-connecting-github-to-chatgpt) is optional and subject to availability.

## Recommended use cases

![Four practical ChatAutoRun workflows: coding, review, writing and iterative experiments.](assets/mcp-use-cases.svg)

### 01 · Coding & debugging

**Get unstuck on difficult implementation tasks.** Connect GitHub in ChatGPT so it can reason about authorized repository code. Your agent can implement the suggested solution, run tests and ask ChatGPT for help with failures.

> **Ask your agent:** “Use ChatAutoRun to ask ChatGPT to investigate this failing test using our GitHub repository. Implement the fix, run the tests and bring the results back for another round if needed.”

### 02 · Code review & quality assurance

**Get another set of eyes before merging.** Have ChatGPT review a diff, challenge design decisions and suggest missing tests. Your agent verifies the findings, fixes confirmed issues and requests another review.

> **Ask your agent:** “Send this change to ChatGPT for a review of regressions and edge cases. Verify its findings, fix confirmed issues and request a final review.”

### 03 · Writing, editing & documentation

**Make your next draft better.** Have ChatGPT critique a README, article, report or specification. Your agent applies the useful feedback to the actual files and sends the revised version back for another editorial pass.

> **Ask your agent:** “Ask ChatGPT to review our README as a first-time user. Apply the feedback and run a second editorial pass before presenting the final version.”

### 04 · Iterative problem solving & research

**Keep working when one answer isn't enough.** Let your agent and ChatGPT compare ideas, test hypotheses and refine a solution with new evidence. Continue the same project conversation instead of starting from scratch.

> **Ask your agent:** “Ask ChatGPT for three ways to improve this algorithm. Test the most promising idea, report the results and repeat for up to three rounds.”

These are example workflows. Your agent performs edits, tests and follow-ups with its own tools; ChatAutoRun provides prompt delivery, queueing and correlated answer retrieval.

## How it works

Connect an existing ChatGPT Web conversation and explicitly approve access. Your MCP client can then send a single prompt, queue up to 10 prepared prompts or retrieve the corresponding answer before deciding on its next action. GitHub context is supplied by ChatGPT's optional integration.

**Compatible with any MCP client supporting local stdio servers.** Claude Code, Codex CLI, Cursor, VS Code / GitHub Copilot, Claude Desktop, Gemini CLI, Cline, Roo Code, OpenCode and custom agents are examples.

## Quickstart

Python 3.11+ · Chrome 120+ · Windows or Linux · Matching MCP-enabled Chrome companion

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
.venv/bin/sb11-install
```

Windows (PowerShell):

```powershell
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\sb11-install.exe
```

The current source installer registers the native host and prints generic MCP configuration with absolute paths. The older v0.2.0 preview installer uses a legacy output format; use the explicit client examples below if installing that release. [Release assets and checksums](https://github.com/Aimino-Tech/chatautorun-mcp/releases/tag/v0.2.0-preview) are available.

#### 2. Connect your MCP client

For clients using standard mcpServers JSON, merge the printed entry into your existing configuration:

```json
{
  "mcpServers": {
    "chatautorun": {
      "command": "/absolute/path/to/.venv/bin/sb11-mcp",
      "args": []
    }
  }
}
```

On Windows use the absolute path to sb11-mcp.exe in the virtual environment. Preserve the generated runtime/actor arguments if you use a custom binding. See [Claude, Cursor, Codex, VS Code, Gemini CLI and other clients](docs/clients.md).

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
