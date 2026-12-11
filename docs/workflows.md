# Example workflows

Your local agent performs file edits, verification and follow-up decisions using its own tools. ChatAutoRun delivers prompts, waits for replies and returns correlated answers from one approved ChatGPT conversation.

### 01 / Writing & editing

Your agent drafts an article, proposal or report. ChatGPT critiques the argument and clarity; your agent revises the actual file and requests another editorial pass. No coding required.

> Draft an article from my notes. Ask ChatGPT to challenge the hook, structure and clarity. Revise the draft using its feedback and request a final review.

### 02 / Research, planning & batch queues

Instead of sending each question yourself, queue up to 10 ordered prompts in one batch in your ChatGPT conversation. Your agent gathers the answers and turns them into a usable research brief.

> Queue five research questions about our competitors: positioning, pricing, weaknesses, user complaints and opportunities. Wait for the answers, verify the sources and save a prioritized research brief.

### 03 / Batch image generation

Turn ChatGPT Web's image generator into a batch workflow. Queue up to 10 distinct image prompts at once, or set a repeat count of 1–50 on a waiting job. The prompts run in order; ChatGPT Web generates and displays the images in the conversation.

To prepare a batch safely, pause the queue, submit the prompts, set repeats on the returned waiting jobs, then resume the queue. Set repeats before a job is first claimed.

> Create a consistent campaign for a fictional product. Prepare 10 distinct scene prompts, pause the queue, submit them as one batch, set each waiting job to 3 total runs (30 prompt runs overall), then resume. Keep the product, branding and visual style consistent across all prompt runs.

### 04 / Coding & architecture

Stuck on a bug that spans multiple files? Let ChatGPT investigate the authorized GitHub repository. Your coding agent implements the proposed fix and tests it locally.

> Ask ChatGPT to investigate the failing token-refresh test using our connected GitHub repo. Send the error log and what we tried, implement the proposed fix and run the tests.

### 05 / Code & PR reviews

Ask ChatGPT for a second opinion on changes before merging. Your agent verifies the findings, fixes confirmed issues and requests another review.

> Send my current diff to ChatGPT. Look for concrete bugs, race conditions and missing regression tests. Verify each finding, fix real issues and run a final check.

Your agent performs file edits, verification and follow-up decisions using its own tools. ChatAutoRun handles prompt delivery, waiting and answer retrieval. Generated images remain in the ChatGPT conversation; MCP returns correlated rendered text and job status, not image files.

## Compatibility and control

Claude Desktop, Claude Code, Cursor, Codex CLI, Gemini CLI, Cline, Roo Code, VS Code, OpenCode and other local stdio MCP clients can connect. See [client configurations](clients.md).

Any local stdio MCP client can use the server. Remote HTTP and macOS native-host support are not qualified in this release.

The server returns correlated rendered assistant text, not authenticated API responses. Navigation, closure or disconnection revokes new requests; previously queued jobs may continue. Your MCP client may forward data to its own model provider. Use the same request ID to reconcile uncertain delivery before retrying.

[Tool reference](usage.md) · [Security](../SECURITY.md) · [Privacy](../PRIVACY.md) · [Release checks](release.md). Applicable [OpenAI terms](https://openai.com/policies/terms-of-use/) and usage limits apply.

GitHub integration is optional and depends on availability. ChatGPT plan and model limits apply; your agent may have separate usage costs. For browser-only prompt queues and repeat, see [ChatAutoRun OSS](https://github.com/Aimino-Tech/chatautorun-oss).
