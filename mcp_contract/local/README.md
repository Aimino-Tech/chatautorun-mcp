# Windows and Linux setup

ChatAutoRun MCP delegates prompts, tracks completion and retrieves the corresponding rendered assistant answers with a compatible MCP-enabled companion. A matching, qualified companion extension ZIP and platform-permission review are release prerequisites. The currently published browser extension is not a verified MCP companion.

## Requirements

Chrome 120+, Python 3.11+ (3.12 recommended), a local stdio MCP client, your own signed-in ChatGPT Web access and an active computer. Download the matching extension from the publisher's qualified release, verify its SHA-256 checksum, extract to a permanent directory and load unpacked in chrome://extensions with Developer mode enabled. Disable conflicting copies. Check its ID; the standard unpacked ID is dddpdehleflcpcdmecdoamdmkmgbkmhc.

## Windows (PowerShell)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\chatautorun-install.exe
```

## Linux

```sh
python3 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/chatautorun-install
```

Run from the repository root. The installer registers the current-user native host and prints absolute executable paths and generic mcpServers configuration on current main. Merge the entry into your local MCP client configuration; preserve other settings. No administrator rights required. See [client-specific examples](../../docs/clients.md). For older preview releases, adapt the printed command array manually.

Open an existing saved ChatGPT conversation, refresh once after an extension upgrade, open the companion popup, and explicitly Allow control. Restart your MCP client and list its MCP tools.

Try: **Use SB11 to send "Reply with MCP WORKS only" to the connected ChatGPT conversation and return its answer.** Your MCP client should use `send_and_get_response` with the selected conversation ID, a fresh request ID and a suitable timeout (for example 90 seconds). Verify one prompt in Chrome and the corresponding returned text. Expected: `status=completed`, `answer=MCP WORKS`, `source=extension_dom`, `capture_method=visible_dom`, `verified_provider_response=false`.

Use chatautorun-check status (from the virtual environment) to confirm gateway_connected=true, the selected conversation_id and can_submit=true. Expect `response_capture_available=true` and `can_read_responses=true` with the matching companion. `provider_connected=false` is normal because the answer comes from visible DOM capture, not a provider API.

## Troubleshooting

- Host not found/forbidden: run chatautorun-check diagnose. Disconnect, then rerun chatautorun-install --replace for the standard ID.
- Different trusted companion ID: independently verify the publisher and actual ID before explicitly using --extension-id ID --allow-custom-extension-id. No wildcard allowlist.
- Chromium on Linux: pass --config with the actual absolute NativeMessagingHosts directory.
- Disconnection, navigation, closure or restart: reapprove the exact saved tab. A grant does not automatically transfer to another conversation.
- Timeout: reuse the original request ID and exact prompt to reconcile; never automatically resend a new request. Queued jobs may continue after disconnection.

Completion-only tools are also available when no answer text is needed. To update the installed package from a newer source snapshot, use the same virtual environment and `python -m pip install --upgrade .`, then restart the MCP client. The stable extension ID avoids re-registration when unchanged.

See [tool examples and uninstall](../../docs/usage.md), [security](../../SECURITY.md) and [release checks](../../docs/release.md).

### Aimino three-build compatibility (explicit local opt-in)

The default installer remains pinned to the internal public-key identity
`dddpdehleflcpcdmecdoamdmkmgbkmhc`. Aimino operators with the known Store
build and the previously verified legacy unpacked build may explicitly opt in:

```sh
chatautorun-install --opencode-v1 --replace --allow-aimino-builds
```

This registers exactly the internal ID, Store ID `mdfnoonpnelemjfahmdoalpikfjdlgpc`
and legacy unpacked ID `edpdcopgonloboihpaejmfnkkikchdfj`. The legacy ID is a
path-derived compatibility identity, not a signing key. Use this mode only on
an Aimino-managed computer with the verified local build. Unknown IDs and
wildcards are rejected; one exclusive native host session is permitted at a
time. Finish the current queue and disconnect local control before upgrading
or replacing the registration. Reload the selected extension and explicitly
approve the intended conversation; authorization is not inherited across
builds. To return to the single pinned identity, disconnect then run the same
installer without `--allow-aimino-builds`. Never clear browser storage for this
migration. `chatautorun-check diagnose` lists the registered allowed IDs.
