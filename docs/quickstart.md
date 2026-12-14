# Installation and first prompt

## 1. Install the local MCP server

Requirements: Python 3.11+ (3.12 recommended), Chrome 120+, an active computer and your own ChatGPT access.

The canonical Python distribution for new releases is `chatautorun-mcp`. The previously published `sb11-local-mcp==0.2.3` remains a legacy package-only preview. Use a separate persistent virtual environment; do not install both distributions in one environment because they expose the same modules and commands. The matching MCP-enabled browser companion is a separate prerequisite.

After the new distribution is published, install it with:

```sh
python -m pip install chatautorun-mcp==0.2.3
```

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

The current source installer registers the native host and prints generic MCP configuration with absolute paths. The older v0.2.0 preview uses sb11-install, sb11-mcp and sb11-check and its installer uses a legacy output format; use the explicit client examples below if installing that release. [Release assets and checksums](https://github.com/Aimino-Tech/chatautorun-mcp/releases/tag/v0.2.0-preview) are available.

## 2. Connect your MCP client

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

On Windows use the absolute path to chatautorun-mcp.exe in the virtual environment. Preserve the generated runtime/actor arguments if you use a custom binding. See [Claude, Cursor, Codex, VS Code, Gemini CLI and other clients](clients.md).

## 3. Connect ChatGPT Web (requires compatible companion)

Once a matching, qualified MCP-enabled Chrome companion is available, install it, open a saved ChatGPT conversation and explicitly approve control. Use get_status to verify the selected conversation and response-capture availability.

The current publicly listed browser-only extension is not a verified MCP companion. Do not treat successful server installation as proof of browser connectivity.

## 4. Delegate your first prompt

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