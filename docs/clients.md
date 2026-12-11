# Configure ChatAutoRun MCP with any local MCP client

ChatAutoRun supports any MCP client implementing the local stdio transport. The server uses the official Python MCP SDK; no agent-specific integration or whitelist is required. The client must run the server locally under the same OS user as the Chrome native host. See [installation and preview limitations](../README.md#quickstart). A cloud-only client cannot launch this local subprocess.

Run sb11-install from the installed virtual environment. On current main it prints generic mcpServers JSON; sb11-install --client vscode and --client opencode print alternate formats. --opencode-v1 remains supported. --client legacy restores the previous default output. Older preview releases do not support --client; manually adapt their generated absolute command array.

In the examples below replace /ABS/PATH/sb11-mcp with the actual absolute executable path (Windows: sb11-mcp.exe). If the installer emits --runtime or --actor arguments, preserve them, splitting the command array into executable and arguments. Merge entries rather than overwriting existing settings. Restart the client and approve the server according to its UI.

## Claude Desktop, Cursor, Gemini CLI, Cline and Roo Code

For clients that accept mcpServers JSON:

```json
{"mcpServers":{"chatautorun":{"command":"/ABS/PATH/sb11-mcp","args":[]}}}
```

Use the client's MCP settings. Common files include Claude Desktop's claude_desktop_config.json, Cursor's .cursor/mcp.json and Gemini CLI's .gemini/settings.json. Cline and Roo Code provide MCP configuration through their extension settings; consult the installed client's current schema.

## Claude Code

```sh
claude mcp add --transport stdio chatautorun -- /ABS/PATH/sb11-mcp
```

## VS Code / GitHub Copilot

Merge into .vscode/mcp.json or user MCP configuration:

```json
{"servers":{"chatautorun":{"type":"stdio","command":"/ABS/PATH/sb11-mcp","args":[]}}}
```

## OpenAI Codex CLI

Merge into the Codex config.toml:

```toml
[mcp_servers.chatautorun]
command = "/ABS/PATH/sb11-mcp"
args = []
```

## OpenCode

Merge into opencode.json:

```json
{"mcp":{"chatautorun":{"type":"local","command":["/ABS/PATH/sb11-mcp"]}}}
```

## Custom MCP agents

Launch the installed sb11-mcp executable via a standard MCP SDK stdio client, initialize the connection, list tools and call get_status. Do not assume the browser is connected simply because tools are listed. For live automation, a matching companion and explicit conversation approval are mandatory.

## Compatibility status

These are protocol-compatible setup examples, not evidence that each client has passed live testing. Windows and Linux are documented; macOS and remote HTTP are not qualified. Client sandboxing can block access to the local native host; do not disable unrelated protections to bypass it.

Use the [tool reference](usage.md) and [troubleshooting guide](../mcp_contract/local/README.md).
