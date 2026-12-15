# Installation and first prompt

## 1. Install the local MCP server

Requirements: Python 3.11+ (3.12 recommended), Chrome 120+, an active computer, and signed-in access to the browser provider you want to control. The matching development companion supports ChatGPT, Dots, Muse and Gemini Agent.

The canonical Python distribution for new releases is `chatautorun-mcp`. The old `sb11-local-mcp` PyPI project has been retired and removed. Use a fresh persistent virtual environment for the canonical distribution. The matching MCP-enabled browser companion is a separate prerequisite.

After the new distribution is published, install it with:

```sh
python -m pip install chatautorun-mcp==0.2.4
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

The current source installer registers the native host and prints generic MCP configuration with absolute paths. By default it pins the unpacked development extension ID. If you are deliberately using the Chrome Web Store build or another approved Aimino build, run `chatautorun-install --allow-aimino-builds` instead; this allowlists only the three pinned Aimino extension IDs, not arbitrary extensions. The matching Store companion is not publicly released or live-certified yet, so use the unpacked development companion for current testing. The older v0.2.0 preview uses sb11-install, sb11-mcp and sb11-check and its installer uses a legacy output format; use the explicit client examples below if installing that release. [Release assets and checksums](https://github.com/Aimino-Tech/chatautorun-mcp/releases/tag/v0.2.0-preview) are available.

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

## 3. Connect a supported browser conversation (requires compatible companion)

Once a matching, qualified MCP-enabled Chrome companion is available, install it and explicitly approve control. Open ChatGPT, Dots, Muse or Gemini Agent, then call `list_chats` to discover the exact open conversation and its provider-specific `conversation_id`. Use `get_status` with that ID to verify the binding and response-capture availability.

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