# Windows and Linux setup

ChatAutoRun MCP delegates prompts, tracks completion and retrieves the corresponding rendered assistant answers with a compatible MCP-enabled companion. A matching, qualified companion extension ZIP and platform-permission review are release prerequisites. The currently published browser extension is not a verified MCP companion.

## Requirements

Chrome 120+, Python 3.11+ (3.12 recommended), a local stdio MCP client, an active computer and signed-in access to the provider you want to control. The matching development companion supports ChatGPT, Dots, Muse and Gemini Agent. Download the matching extension from the publisher's qualified release, verify its SHA-256 checksum, extract to a permanent directory and load unpacked in chrome://extensions with Developer mode enabled. Disable conflicting copies. Check its ID; the standard unpacked ID is dddpdehleflcpcdmecdoamdmkmgbkmhc.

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

Open the companion popup and select **Allow all chats** once for the current Chrome profile. Use `list_chats` to discover open, authorized conversations across ChatGPT, Dots, Muse and Gemini Agent. Pass the exact returned `conversation_id` for every job; do not infer IDs from tab titles. Restart your MCP client and list its MCP tools.

Try: **Use SB11 to send "Reply with MCP WORKS only" to the selected conversation and return its answer.** Your MCP client should use `send_and_get_response` with the selected conversation ID, a fresh request ID and a suitable timeout (for example 90 seconds). Verify one prompt in Chrome and the corresponding returned text. Expected: `status=completed`, `answer=MCP WORKS`, `source=extension_dom`, `capture_method=visible_dom`, `verified_provider_response=false`.

Use chatautorun-check status (from the virtual environment) to confirm gateway_connected=true, the selected conversation_id and can_submit=true. Expect `response_capture_available=true` and `can_read_responses=true` with the matching companion. `provider_connected=false` is normal because the answer comes from visible DOM capture, not a provider API.

## Troubleshooting

- Host not found/forbidden: run chatautorun-check diagnose. Disconnect, then rerun chatautorun-install --replace for the standard ID.
- Different trusted companion ID: independently verify the publisher and actual ID before explicitly using --extension-id ID --allow-custom-extension-id. No wildcard allowlist.
- Chromium on Linux: pass --config with the actual absolute NativeMessagingHosts directory.
- Chat navigation or closure invalidates only the affected document binding. Other open saved chats remain available. **Block all chats** revokes the profile grant; the explicit opt-in otherwise persists across browser and extension restarts. Previously queued jobs may continue; existing job receipts are never silently rebound to a replacement document.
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
enable the intended Chrome profile once; authorization is not inherited across
builds. To return to the single pinned identity, disconnect then run the same
installer without `--allow-aimino-builds`. Never clear browser storage for this
migration. `chatautorun-check diagnose` lists the registered allowed IDs.

### Repeat an existing waiting queue item

Use `set_repeat(job_id, repeat_count)` (1–50) before the first send claim. This sets an absolute count on the same job, preserving its queue position, prompt and schedule. It does not enqueue copies. Use `list_jobs` to inspect repeat_total and repeat_remaining. The final result is the last iteration’s correlated reply. Already claimed jobs reject edits with TOO_LATE.

Use `update_job(job_id, prompt?, repeat_count?)` to edit either or both before first claim; original submit ID remains reserved. Use `pause_queue(conversation_id)`, `resume_queue(conversation_id)`, and `inspect_queue(conversation_id)` to control future sends and inspect exact FIFO state. A pause does not cancel in-flight sends; resume only clears MCP-owned pauses. Blocking the MCP connection does not cancel queued work.

Both `get_status` and `list_jobs` accept an optional explicit `conversation_id`; a missing or ambiguous target fails closed rather than falling back to the active chat.

A regular pause holds dispatch, not enqueue. Pause, submit once, set_repeat, then resume to configure a repeat without a send race. can_submit indicates enqueue availability; can_dispatch is false during a pause.
