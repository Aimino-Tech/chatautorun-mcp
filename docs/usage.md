# Usage and tool reference

## Supported conversation targets

The matching development companion supports **ChatGPT, Dots, Muse and Gemini Agent** as conversation targets. Claude, Cursor, Codex, Gemini CLI and other compatible applications are MCP clients that can call the same tools; they are not browser targets. Use `list_chats` to discover the available provider and exact `conversation_id`, then pass that ID to every operation.

| Tool | Purpose |
| --- | --- |
| `get_status` | Check the connected conversation and capture capability |
| `send_and_get_response` | Submit once and return the correlated rendered answer, waiting up to 120 seconds; fails before sending if capture unavailable |
| `submit_prompt` | Enqueue a single prompt |
| `submit_batch` | Enqueue up to ten ordered prompts in one call; partial acceptance is possible |
| `set_repeat` | Set 1–50 total runs on one waiting job before its first send claim |
| `update_job` | Edit the prompt and/or set an absolute repeat count on the same waiting job |
| `pause_queue` / `resume_queue` | Pause or resume automated sends in the selected conversation |
| `inspect_queue` | Read the ordered queue and its current status |
| `get_result` | Job status and captured answer if available |
| `list_jobs` | Selected-conversation job metadata |
| `cancel_job` | Cancel an unclaimed job |
| `wait_for_job` | Wait up to 20 seconds for delivery-status progress |
| `send_and_wait` | Submit once and wait for the same job's answer or explicit pending/unavailable status |
| `wait_for_completion` | Wait for observed reply-completion metadata |
| `send_and_wait_for_completion` | Submit once and wait for completion metadata |

## Batch image-generation workflow

For a controlled image batch:

1. Call `pause_queue` for the target conversation.
2. Call `submit_batch` with up to 10 ordered prompts. Give every item a unique, stable `request_id`.
3. Use each accepted result's `job_id` with `set_repeat` (1–50 total runs), before that job is first claimed.
4. Call `inspect_queue` to verify the order and repeat counts.
5. Call `resume_queue`. Track each job with `get_result` or the completion tools.

A repeat count is the total number of runs, not an additional number added to the first run. Repeating `set_repeat` with the same arguments is idempotent while the job remains unclaimed. Once a job has been claimed, the repeat setting is too late.

Example `send_and_get_response` arguments:

```json
{"conversation_id":"ID_FROM_GET_STATUS","prompt":"Review this plan","request_id":"review-001","timeout_seconds":90}
```

Answers identify `source=extension_dom`, `capture_method=visible_dom`, and `verified_provider_response=false`. Use the same request ID and exact prompt to reconcile uncertain delivery. Timeout does not cancel the job.

## Direct client

Activate your virtual environment and use:

```sh
sb11-check status
sb11-check submit --conversation CHAT_ID --request-id manual-001 --prompt "Reply with MCP WORKS only"
sb11-check result --job-id JOB_ID
sb11-check jobs --limit 20
sb11-check cancel --job-id JOB_ID
sb11-check diagnose
```

The direct client supports `send-wait --seconds 1..120` and `wait --seconds 1..20`. Initialization and catalog discovery retain a 30-second deadline. Each valid wait tool receives a read deadline of at least its requested server wait plus 10 seconds, so the client does not cut off a longer wait prematurely. Timeout is not proof of failed delivery; reconcile the same request ID rather than submitting a new one.

## Optional offline conversation access

Append these arguments to the server command array:

```json
["--conversation-export", "/absolute/path/to/conversations.json",
 "--export-conversation", "EXACT_CONNECTED_CONVERSATION_ID"]
```

An official ChatGPT export ZIP is also supported. Restart the server after changing the snapshot. read_conversation returns bounded offline text (live=false). get_exported_response requires an unambiguous confirmed user message and matching prompt digest. Neither is proof of live provider freshness. No tool initiates an export or accepts arbitrary paths at call time.

## Upgrade and uninstall

Disconnect before upgrading; reinstall in the same environment, rerun the installer with --replace when needed, restart the client and approve again.

To uninstall, disconnect and stop the MCP client. Remove its SB11 configuration entry and only the SB11 native host registration: Windows current-user Chrome NativeMessagingHosts subkey de.aimino.sb11_queue (both registry views if present), or Linux de.aimino.sb11_queue.json in the NativeMessagingHosts directory used at install. Uninstall chatautorun-mcp (or sb11-local-mcp if using the legacy distribution). The private runtime path is reported by sb11-check diagnose; remove it only if you intend to discard its local configuration. Do not delete unrelated Chrome/agent files.
