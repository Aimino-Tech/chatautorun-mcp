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

Open the companion popup and select **Allow all chats** once for the current Chrome profile. This is profile-wide consent. For test-only work, call `list_chats(provider=..., conversation_id=...)` with the exact QA conversation so only that target is returned; omit `conversation_id` only when intentionally listing every authorized conversation for that provider. Restart your MCP client and list its MCP tools.

Try: **Use SB11 to send "Reply with MCP WORKS only" to the selected test conversation on the chosen provider and return its answer.** Your MCP client should use `send_and_get_response` with the selected provider and exact conversation ID, a fresh request ID and a suitable timeout (for example 90 seconds). Verify one prompt in the matching provider tab and the corresponding returned text. Expected: `status=completed`, `answer=MCP WORKS`, `source=extension_dom`, `capture_method=visible_dom`, `verified_provider_response=false`.

Use chatautorun-check status (from the virtual environment) to confirm gateway_connected=true, the selected conversation_id and can_submit=true. Expect `response_capture_available=true` and `can_read_responses=true` with the matching companion. `provider_connected=false` is normal because the answer comes from visible DOM capture, not a provider API.

## Troubleshooting

- Host not found/forbidden: run chatautorun-check diagnose. Disconnect, then rerun chatautorun-install --replace for the standard ID.
- Different trusted companion ID: independently verify the publisher and actual ID before explicitly using --extension-id ID --allow-custom-extension-id. No wildcard allowlist.
- Chromium on Linux: pass --config with the actual absolute NativeMessagingHosts directory.
- Chat navigation or closure invalidates only the affected document binding. Other open saved chats remain available. **Block all chats** revokes the profile grant; the explicit opt-in otherwise persists across browser and extension restarts. Previously queued jobs may continue; existing job receipts are never silently rebound to a replacement document.
- Timeout: reuse the original request ID and exact prompt to reconcile; never automatically resend a new request. Queued jobs may continue after disconnection.

Completion-only tools are also available when no answer text is needed. To update the installed package from a newer source snapshot, use the same virtual environment and `python -m pip install --upgrade .`, then restart the MCP client. The stable extension ID avoids re-registration when unchanged.

See [tool examples and uninstall](../../docs/usage.md), [security](../../SECURITY.md) and [release checks](../../docs/release.md).

### Aimino four-build compatibility (explicit local opt-in)

The default installer remains pinned to the internal public-key identity
`dddpdehleflcpcdmecdoamdmkmgbkmhc`. Aimino operators with the known Store
build, previously verified legacy unpacked build, and the v2.0.81 QA unpacked
build may explicitly opt in:

```sh
chatautorun-install --opencode-v1 --replace --allow-aimino-builds
```

This registers exactly the internal ID, Store ID `mdfnoonpnelemjfahmdoalpikfjdlgpc`,
legacy unpacked ID `edpdcopgonloboihpaejmfnkkikchdfj`, and v2.0.81 development
unpacked ID `kmjilpaaifcmbgbhogfojdhdejdenedb`. The legacy and v2.0.81 IDs are
path-derived compatibility identities, not signing keys. The v2.0.81 ID is tied
to `/home/xdn/Desktop/ChatAutoRun-DEV-v2.0.81-UNQUALIFIED`; moving that
directory changes the unpacked ID. This is a local Aimino QA exception, not a
claim that the v2.0.81 companion is release-qualified.

For least privilege on that v2.0.81 profile, register only its exact origin:

```sh
chatautorun-install --extension-id kmjilpaaifcmbgbhogfojdhdejdenedb --allow-custom-extension-id --replace
```

That writes only `chrome-extension://kmjilpaaifcmbgbhogfojdhdejdenedb/` to the
native-host `allowed_origins`. Use `--allow-aimino-builds` only when all four
known Aimino IDs are intentionally needed. Unknown IDs and wildcards are
rejected; there is one exclusive native host session at a time. Finish the
current queue and disconnect local control before upgrading or replacing the
registration. Reload the selected extension and explicitly enable the intended
Chrome profile once; profile-wide chat consent is a separate explicit action
and is not inherited across builds. To return to the single pinned identity,
disconnect then run the installer without either opt-in flag. Never clear
browser storage for this migration. `chatautorun-check diagnose` lists the
registered allowed IDs. Existing three-ID registrations remain readable so
they can be safely replaced by the four-ID compatibility registration. The
live MCP catalog exposes `provider=chatgpt|muse|dots|gemini` on scoped and job
tools; `list_chats` additionally accepts `all` and an optional exact
`conversation_id`. A supplied provider must match the conversation or
immutable job binding.

### Repeat an existing waiting queue item

Use `set_repeat(job_id, repeat_count)` (1–50) before the first send claim. This sets an absolute count on the same job, preserving its queue position, prompt and schedule. It does not enqueue copies. Use `list_jobs` to inspect repeat_total and repeat_remaining. The final result is the last iteration’s correlated reply. Already claimed jobs reject edits with TOO_LATE.

Use `update_job(job_id, prompt?, repeat_count?)` to edit either or both before first claim; original submit ID remains reserved. Use `pause_queue(conversation_id)`, `resume_queue(conversation_id)`, and `inspect_queue(conversation_id)` to control future sends and inspect exact FIFO state. A pause does not cancel in-flight sends; resume only clears MCP-owned pauses. Blocking the MCP connection does not cancel queued work.

Both `get_status` and `list_jobs` accept an optional explicit `conversation_id`; a missing or ambiguous target fails closed rather than falling back to the active chat.

A regular pause holds dispatch, not enqueue. Pause, submit once, set_repeat, then resume to configure a repeat without a send race. can_submit indicates enqueue availability; can_dispatch is false during a pause.
