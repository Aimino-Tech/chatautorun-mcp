# Configure ChatAutoRun MCP with any local MCP client

ChatAutoRun supports any MCP client implementing the local stdio transport. The server uses the official Python MCP SDK; no agent-specific integration or whitelist is required. The client must run the server locally under the same OS user as the Chrome native host. See [installation and preview limitations](../README.md#quickstart). A cloud-only client cannot launch this local subprocess.

Run chatautorun-install from the installed virtual environment. On current main it prints generic mcpServers JSON; chatautorun-install --client vscode and --client opencode print alternate formats. --opencode-v1 remains supported. --client legacy restores the previous default output. Older preview releases do not support --client; manually adapt their generated absolute command array. The downloadable v0.2.0 preview uses sb11-mcp, sb11-install and sb11-check. Branded commands are available when installing current main.

In the examples below replace /ABS/PATH/chatautorun-mcp with the actual absolute executable path (Windows: chatautorun-mcp.exe). If the installer emits --runtime or --actor arguments, preserve them, splitting the command array into executable and arguments. Merge entries rather than overwriting existing settings. Restart the client and approve the server according to its UI.

## Claude Desktop, Cursor, Gemini CLI, Cline and Roo Code

For clients that accept mcpServers JSON:

```json
{"mcpServers":{"chatautorun":{"command":"/ABS/PATH/chatautorun-mcp","args":[]}}}
```

Use the client's MCP settings. Common files include Claude Desktop's claude_desktop_config.json, Cursor's .cursor/mcp.json and Gemini CLI's .gemini/settings.json. Cline and Roo Code provide MCP configuration through their extension settings; consult the installed client's current schema.

## Claude Code

```sh
claude mcp add --transport stdio chatautorun -- /ABS/PATH/chatautorun-mcp
```

## VS Code / GitHub Copilot

Merge into .vscode/mcp.json or user MCP configuration:

```json
{"servers":{"chatautorun":{"type":"stdio","command":"/ABS/PATH/chatautorun-mcp","args":[]}}}
```

## OpenAI Codex CLI

Merge into the Codex config.toml:

```toml
[mcp_servers.chatautorun]
command = "/ABS/PATH/chatautorun-mcp"
args = []
```

## OpenCode

Merge into opencode.json:

```json
{"mcp":{"chatautorun":{"type":"local","command":["/ABS/PATH/chatautorun-mcp"]}}}
```

## Custom MCP agents

Launch the installed chatautorun-mcp executable via a standard MCP SDK stdio client, initialize the connection, list tools and call get_status. Do not assume the browser is connected simply because tools are listed. For live automation, a matching companion and explicit conversation approval are mandatory.

## Compatibility status

These are protocol-compatible setup examples, not evidence that each client has passed live testing. Windows and Linux are documented; macOS and remote HTTP are not qualified. Client sandboxing can block access to the local native host; do not disable unrelated protections to bypass it.

Use the [tool reference](usage.md) and [troubleshooting guide](../mcp_contract/local/README.md).
