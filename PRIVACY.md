# Privacy

The MCP bridge runs locally and does not require a cloud account, send telemetry or independently call browser-provider APIs. ChatGPT, Dots, Muse and Gemini Agent remain separate services; any model provider configured in the MCP client is also separate.

When the user explicitly enables all chats in the Chrome profile, open conversation titles and provider-specific IDs, prompts, job IDs, queue metadata and correlated visible assistant text from supported providers may pass through the extension, native host and local MCP process. The compatible extension retains bounded captured replies (20, 2 MiB total, 24-hour retrieval limit). The MCP client may forward prompts and answers to its configured model provider. Block all chats revokes access but does not erase existing queue jobs or all stored data.

Optional export access uses only an explicitly selected local offline snapshot, not live history. Keep local runtime keys and exports private. Do not attach private conversations or logs to public issues.
