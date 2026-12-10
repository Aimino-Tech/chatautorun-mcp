# ChatAutoRun MCP – Connect AI Agents to ChatGPT Web

## Stop switching between AI tools.

**Less switching. More connected AI work.**

Already working with an AI agent and ChatGPT Web? Stop manually copying prompts between them. ChatAutoRun MCP connects your local agent to an existing ChatGPT Web conversation, so you can delegate tasks, retrieve ChatGPT's rendered answers and continue working from your agent's workspace.

**Local MCP · OpenCode · Google Chrome · Free Python developer preview**

[Download MCP 0.2.0 — Python Developer Preview (ZIP)](https://github.com/Aimino-Tech/chatautorun-mcp/releases/download/v0.2.0-preview/chatautorun-mcp-v0.2.0.zip) · [Python wheel](https://github.com/Aimino-Tech/chatautorun-mcp/releases/download/v0.2.0-preview/sb11_local_mcp-0.2.0-py3-none-any.whl) · [SHA-256 checksums](https://github.com/Aimino-Tech/chatautorun-mcp/releases/download/v0.2.0-preview/mcp-SHA256SUMS.txt) · [Release notes](../../releases/tag/v0.2.0-preview)

**Python package preview only:** the matching MCP-enabled Chrome companion is not included. Full browser integration is not yet publicly installable.

![ChatAutoRun MCP example workflow: an OpenCode agent delegates a prompt to ChatGPT Web and receives the corresponding rendered assistant answer](assets/mcp-workflow.svg)

*Example workflow: prompt delegation and rendered-answer retrieval via local MCP (illustration, not a live screenshot).*

| Connect | Delegate | Collaborate |
| --- | --- | --- |
| Connect an existing ChatGPT Web conversation. | Send prepared prompts from your agent. | Receive the corresponding answer in your agent's workspace. |

## What can you automate?

| Use case | What you can achieve |
| --- | --- |
| Code review | Delegate an implementation review and bring the answer back to your agent. |
| Second opinions | Send a technical question to an existing ChatGPT conversation and retrieve its answer. |
| Batch research | Submit a sequence of prepared research prompts in one request. |
| Iterative improvement | Use returned answers to inform successive review and refinement steps. |
| Multi-step workflows | Coordinate prepared tasks, track progress and retrieve their answers. |

## Key features

### Prompt delegation — Work across AI tools

- Send individual prompts or ordered batches of up to 10 prompts.
- Use your existing, explicitly authorized ChatGPT Web conversation.
- Reuse the ChatAutoRun queue and native sender.

### Workflow coordination — Stay in control

- Track individual job status and observed reply completion.
- Cancel unclaimed queued jobs.
- Recover job status with stable request and job IDs rather than automatically resending.

### Answer retrieval — Continue working from your agent

- Send a prompt and receive its corresponding rendered assistant answer using `send_and_get_response` (up to 120 seconds per call).
- Retrieve captured answers for existing jobs with `get_result`; `send_and_wait` can also return a captured answer.
- Use completion-only tools when you only need observed reply status.

Answers are correlated to MCP-submitted jobs in the explicitly approved chat. They are captured from the visible browser DOM, not a provider API or cryptographically authenticated transcript. Full arbitrary live conversation history is not supported; optional user-selected offline export tools are documented separately. The batch limit is source-defined; exact-release qualification is pending.

## Get started

1. **Install:** Download the matching MCP-enabled Chrome extension ZIP once a qualified release is available. Verify its checksum and load it unpacked in Chrome. Disable conflicting copies.
2. **Configure:** Install the local MCP package in a Python virtual environment and merge the installer's generated server configuration into OpenCode.
3. **Connect:** Open a saved ChatGPT Web conversation, explicitly allow control in the companion extension and check the connection from your agent.
4. **Delegate:** Ask OpenCode to send a test prompt and return ChatGPT's answer.

Requires Chrome 120+, Python 3.11+ (3.12 recommended), your own ChatGPT access, an active browser and computer, and the matching MCP-enabled extension. See [Windows and Linux setup](mcp_contract/local/README.md).

The Python package is available as a developer preview; a qualified public companion remains pending. The existing OSS and Chrome extension are not verified MCP companions.

## Local connection. Explicit control.

- Local MCP transport with an authenticated native-messaging bridge, without a separate hosted Aimino gateway.
- Explicit authorization of the selected conversation; navigation, closure or disconnection revokes new requests.
- No ChatGPT session-token extraction or arbitrary live conversation-history access.
- Captured reply text may be forwarded by your MCP client to its configured model provider; review its permissions and privacy policy.

Already queued jobs may continue after disconnecting. Normal ChatGPT limits apply. Reconcile uncertain delivery before creating a new request ID. The MCP client may require separate model access. Use only permitted integrations and follow applicable [OpenAI terms](https://openai.com/policies/terms-of-use/) and usage rules.

See [License](LICENSE), [Windows and Linux setup](mcp_contract/local/README.md), [tool reference](docs/usage.md), [security](SECURITY.md) and [privacy](PRIVACY.md).

## Prefer browser-only automation?

[ChatAutoRun OSS](https://github.com/Aimino-Tech/chatautorun-oss) provides free, open-source prompt queueing and repeat directly in ChatGPT Web.

<table>
<tr>
<td width="240" valign="middle"><a href="https://chromewebstore.google.com/detail/chatautorun-v19-dev-previ/mdfnoonpnelemjfahmdoalpikfjdlgpc"><img src="assets/chatautorun-extension-promo.png" width="220" alt="ChatAutoRun Chrome extension — Less prompting. More done."></a></td>
<td valign="middle"><strong>ChatAutoRun Chrome Extension</strong><br>
Free browser automation with queue, repeat, interval scheduling and automatic chat rollover.<br><br>
<a href="https://chromewebstore.google.com/detail/chatautorun-v19-dev-previ/mdfnoonpnelemjfahmdoalpikfjdlgpc">Get it on the Chrome Web Store</a></td>
</tr>
<tr>
<td width="240" valign="middle"><a href="https://www.youtube.com/watch?v=uFbHvf8xSAM"><img src="assets/chatautorun-demo-preview.svg" width="220" alt="Play the ChatAutoRun Chrome extension demo on YouTube"></a></td>
<td valign="middle"><strong>See ChatAutoRun in action</strong><br>
See how queue and repeat reduce manual follow-ups in ChatGPT Web.<br><br>
<a href="https://www.youtube.com/watch?v=uFbHvf8xSAM">Watch the demo on YouTube</a></td>
</tr>
</table>

The demo showcases browser-based automation, not the MCP integration. The published Chrome extension is not a verified MCP companion.

---

**Connect your AI workflows.**

Built by [Aimino](https://aimino.de/). Independent of OpenAI.
