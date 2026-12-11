# ChatAutoRun MCP — Open-source ChatGPT Web MCP server

[![MIT license](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE) [![MCP contract tests](https://github.com/Aimino-Tech/chatautorun-mcp/actions/workflows/mcp-ci.yml/badge.svg)](https://github.com/Aimino-Tech/chatautorun-mcp/actions/workflows/mcp-ci.yml) [![Release](https://img.shields.io/github/v/release/Aimino-Tech/chatautorun-mcp?include_prereleases)](https://github.com/Aimino-Tech/chatautorun-mcp/releases) [![Python](https://img.shields.io/badge/Python-3.11%2B-blue)](https://www.python.org/)

**Connect any AI agent with local stdio MCP support to ChatGPT Web.** Delegate prompts, automate prompt queues and retrieve corresponding ChatGPT answers from your own AI workspace.

Local-first · Client-agnostic · MIT licensed · Python · Chrome

[Download developer preview](https://github.com/Aimino-Tech/chatautorun-mcp/releases/tag/v0.2.0-preview) · [Quickstart](#quickstart) · [Client setup](docs/clients.md) · [MCP tools](docs/usage.md) · [Contribute](CONTRIBUTING.md)

> **Developer preview:** The Python MCP server is available as source and downloadable packages. A matching, qualified MCP-enabled Chrome companion is not yet publicly available. The public package alone cannot complete live browser automation. PyPI and official MCP Registry availability are not confirmed.

![ChatAutoRun MCP workflow: a local AI agent delegates a prompt to ChatGPT Web and receives a corresponding rendered assistant answer](assets/mcp-workflow.svg)

*Illustrative workflow, not a live MCP recording. OpenCode in the illustration is just one possible client.*

## Why ChatAutoRun MCP?

Stop manually moving prompts and answers between your AI tools. Use an existing, explicitly authorized ChatGPT Web conversation as part of your agent's workflow.

- **Prompt automation:** Submit a single prompt or an ordered batch of up to 10 prompts.
- **Response retrieval:** Retrieve the corresponding rendered ChatGPT answer from an MCP-submitted job.
- **Workflow orchestration:** Track jobs, wait for completion and cancel unclaimed jobs.
- **Local-first:** Standard MCP stdio transport and an authenticated Chrome native-messaging bridge, with no separate hosted Aimino gateway.
- **Client-agnostic:** No dependency on a particular IDE, agent, model provider or MCP client.

Example use cases: code review, research delegation, second opinions, prompt chaining and iterative refinement.

## MCP client compatibility

**Compatible with any MCP client supporting local stdio servers.** ChatAutoRun implements the Model Context Protocol using the official Python MCP SDK. There is no client-specific integration required. The following popular clients are examples, not an exhaustive compatibility list. The server must run under the same OS user as the browser bridge.

| Client | Configuration |
| --- | --- |
| Claude Desktop, Cursor, Gemini CLI | Standard mcpServers JSON |
| Claude Code | Local stdio CLI registration or JSON |
| VS Code / GitHub Copilot | servers JSON |
| Codex CLI | TOML or local CLI registration |
| Cline / Roo Code | Local stdio MCP configuration |
| OpenCode | Local command array |
| Custom Python / TypeScript agents | Standard MCP SDK |
| Cloud-only / remote HTTP clients | Not supported by this local transport |

See [client-specific examples](docs/clients.md). Windows and Linux are the documented native-host targets; macOS is not qualified. Compatibility is defined by the standard MCP transport and tool protocol, not by an agent whitelist. Browser integration is validated separately.

## Quickstart

### 1. Install the local MCP server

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

### 2. Connect your MCP client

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

### 3. Connect ChatGPT Web (requires compatible companion)

Once a matching, qualified MCP-enabled Chrome companion is available, install it, open a saved ChatGPT conversation and explicitly approve control. Use get_status to verify the selected conversation and response-capture availability.

The current publicly listed browser-only extension is not a verified MCP companion. Do not treat successful server installation as proof of browser connectivity.

### 4. Delegate your first prompt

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

## MCP tools

| Tool | Purpose |
| --- | --- |
| get_status | Check connection and response-capture capability |
| submit_prompt / submit_batch | Submit one prompt or an ordered batch |
| send_and_get_response | Submit once and retrieve correlated rendered text |
| get_result / list_jobs | Retrieve job results and metadata |
| cancel_job | Cancel an unclaimed job |
| wait_for_job / wait_for_completion | Wait for progress or observed completion |

See the [complete tool reference](docs/usage.md), [native host setup](mcp_contract/local/README.md) and [security model](SECURITY.md).

## Privacy and limitations

Only the explicitly approved saved conversation is controllable. Navigation, closure or disconnection revokes new requests; already queued jobs may continue. Answers are DOM captures correlated to submitted jobs, not provider-authenticated API responses. Arbitrary live conversation history and session-token extraction are not supported. An optional offline export reader is documented separately.

Your MCP client may forward prompts or answers to its configured model provider. Normal ChatGPT limits and applicable [OpenAI terms](https://openai.com/policies/terms-of-use/) apply. See [privacy](PRIVACY.md), [security](SECURITY.md) and [release readiness](docs/release.md).

## Open source

MIT licensed. Bug reports, reproducible tests and contributions are welcome. See [contributing](CONTRIBUTING.md), [code of conduct](CODE_OF_CONDUCT.md) and [changelog](CHANGELOG.md). Never submit private conversations, runtime keys or browser session data.

## Related project: ChatAutoRun OSS

For browser-only ChatGPT prompt queueing, repeat and scheduling, see [ChatAutoRun OSS](https://github.com/Aimino-Tech/chatautorun-oss), the [Chrome Web Store listing](https://chromewebstore.google.com/detail/chatautorun-v19-dev-previ/mdfnoonpnelemjfahmdoalpikfjdlgpc) and the [browser automation demo](https://www.youtube.com/watch?v=uFbHvf8xSAM). These demonstrate the browser-only product, not the MCP integration.

Built by [Aimino](https://aimino.de/). Independent of OpenAI.
