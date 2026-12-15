# Set up ChatAutoRun MCP with your AI agent

ChatAutoRun MCP connects a local AI client to an approved browser conversation. The setup has two parts. Your agent installs the local server and configures your MCP client. You load the matching Chrome companion and decide whether to grant it access.

Copy this message into the AI client you want to set up:

> Install ChatAutoRun MCP on this computer using https://github.com/Aimino-Tech/chatautorun-mcp/blob/main/docs/AGENT_SETUP.md. Preserve my existing MCP settings. Tell me when I need to act in Chrome, then verify the setup with one test prompt after I approve the target conversation and the test.

## 1. Check what you need

- A Windows or Linux computer with Git, Python 3.11 or newer (3.12 recommended), Chrome 120 or newer, and a local **stdio MCP** client such as Codex. Run setup under the same OS user as Chrome. A cloud-only agent cannot start the local server.
- For a live test, a matching **MCP-enabled Chrome companion** and a signed-in, saved conversation in ChatGPT, Dots, Muse, or Gemini Agent.

The v0.2.4 preview provides the Python server only. The matching public companion release is pending, and the browser-only Web Store extension is unverified for MCP. If you have preview access, ask the Aimino release owner for the exact development companion ZIP that matches your server and its SHA-256 checksum. If you lack the verified ZIP, you can still install the server and verify MCP tool discovery. Report the browser connection and live test as blocked by the missing companion.

## 2. Install the local server

**Agent:** Clone the source into a folder the user plans to keep. If you already have this repo locally, start at the repository root and skip the clone. The commands below target current source. Older preview packages use the `sb11-*` commands.

On Windows, run in PowerShell:

```powershell
git clone https://github.com/Aimino-Tech/chatautorun-mcp.git
Set-Location chatautorun-mcp
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
```

If Python 3.11 is installed instead, use `py -3.11 -m venv .venv`. If the `py` launcher is unavailable, check `python --version` and use `python -m venv .venv` if it reports Python 3.11 or newer.

On Linux:

```sh
git clone https://github.com/Aimino-Tech/chatautorun-mcp.git
cd chatautorun-mcp
python3 -m venv .venv
.venv/bin/python -m pip install .
```

Use the persistent virtual environment for the server and native host. Chrome's registration points to the installed executable by its absolute path.

## 3. Register the Chrome native host and configure your AI client

**Agent:** If a ChatAutoRun or SB11 installation is already present, show the user what would change and get their approval before replacing it. The installer writes the current user's Chrome native host registration and prints the server command and arguments as JSON. It leaves client configuration to you. Use the default pinned extension ID for this guide.

### Codex on Windows

Check `codex mcp list` for existing entries. For a fresh registration, run these commands from the repo root:

```powershell
$installerOutput = .\.venv\Scripts\chatautorun-install.exe
if ($LASTEXITCODE -ne 0) { throw 'ChatAutoRun native host registration failed.' }
$server = ($installerOutput | Out-String | ConvertFrom-Json).mcpServers.chatautorun
$launch = @($server.command) + @($server.args)
codex mcp add chatautorun -- @launch
if ($LASTEXITCODE -ne 0) { throw 'Codex MCP registration failed.' }
codex mcp get chatautorun
```

This carries over the installer's absolute path, `--runtime`, and `--actor`. Restart Codex or reload its MCP configuration so the session can discover the new tools.

### Other clients and Linux

Run `.\.venv\Scripts\chatautorun-install.exe` on Windows or `.venv/bin/chatautorun-install` on Linux. Follow the [client configuration examples](clients.md) and merge the printed executable and all arguments into the existing configuration. Restart or reload the client and confirm it can list ChatAutoRun tools.

## 4. Load the companion and approve browser access

**User:** Once you have the matching ZIP, compare its SHA-256 hash with the checksum supplied by the release owner. On Windows, use `Get-FileHash -Algorithm SHA256 -LiteralPath 'C:\path\to\companion.zip'`. On Linux, use `sha256sum /path/to/companion.zip`. Proceed only if the values match.

1. Extract the ZIP to a folder you plan to keep. Open `chrome://extensions` in the Chrome profile you intend to use.
2. Enable **Developer mode**, choose **Load unpacked**, and select the extracted folder containing `manifest.json`. Check that the extension is enabled and its ID is `dddpdehleflcpcdmecdoamdmkmgbkmhc`. If Chrome reports a duplicate, resolve it in that profile before continuing.
3. Open and sign in to a supported provider, then open a saved conversation. In the companion popup, select **Allow all chats** if you want to grant access to supported conversations in this Chrome profile. The grant persists until you choose **Block all chats**. If you decline, the agent can verify the local server and report live setup as awaiting browser approval.

**Agent:** Leave extension installation, sign-in, and grant decisions to the user. Use the MCP tools without reading browser credentials, cookies, or local runtime keys. After approval, call `list_chats` and use the exact returned `conversation_id` for the provider and conversation the user selects.

## 5. Verify the setup with one prompt

**Agent:** Confirm the client can discover ChatAutoRun tools. Call `get_status` with the selected `conversation_id`. Before sending, check `gateway_connected=true`, `can_submit=true`, and `response_capture_available=true`. If the status includes `can_dispatch=false`, have the user resolve the paused queue before testing.

With the user's approval, call `send_and_get_response` once with the selected conversation ID, a fresh request ID, a 90-second timeout, and the prompt `Reply with MCP WORKS only`. The user should see one prompt in Chrome, and the tool should return `status=completed` and `answer=MCP WORKS`. If the result is uncertain, reconcile the original request using the same request ID and exact prompt. A timeout can leave a job queued or in progress.

Report the outcome for each stage: **server installed**, **MCP tools discovered**, **browser connected**, and **test reply received**. If a stage is blocked, name the blocker and the next step. For a missing or forbidden Chrome native host, run the virtual environment's `chatautorun-check diagnose` and follow the [troubleshooting guide](../mcp_contract/local/README.md#troubleshooting).
