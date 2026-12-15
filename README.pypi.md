# ChatAutoRun MCP — local MCP server for browser conversations

Make more of your existing browser AI access. ChatAutoRun is an open-source, local-first MCP server connecting AI agents to explicitly authorized conversations in ChatGPT, Dots, Muse and Gemini Agent through a matching browser companion. Use each service through your own signed-in browser session as a second reasoning partner for coding, code review, writing and iterative problem solving. Delegate prompts, retrieve visible answers and let your agent implement, test and refine its work. ChatGPT, Muse, Gemini and agent usage limits apply.

Compatible with any MCP client supporting local stdio servers through the official Python MCP SDK. No agent-specific integration required. Configuration examples for Claude Desktop, Claude Code, Cursor, VS Code, Codex, Gemini CLI and other local MCP clients are in the [client guide](https://github.com/Aimino-Tech/chatautorun-mcp/blob/main/docs/clients.md).

The canonical distribution name is `chatautorun-mcp`. The retired distribution `sb11-local-mcp` has been removed from PyPI. Use a fresh persistent virtual environment for this distribution.

**Developer preview:** Requires Python 3.11+, Chrome 120+, signed-in access to the selected provider and a matching MCP-enabled Chrome companion. The development companion supports ChatGPT, Dots, Muse and Gemini Agent, but is not yet publicly released. This v0.2.4 package-only preview validates installation and the MCP SDK contract; signed-in Linux/Windows browser compatibility and live revocation are not certified by this release. The Python package alone cannot complete the live browser workflow. Windows and Linux are documented; no remote HTTP transport.

Local authenticated native messaging; answers are visible DOM captures, not provider-authenticated API results. Review [security](https://github.com/Aimino-Tech/chatautorun-mcp/blob/main/SECURITY.md) and applicable provider terms. Independent of OpenAI. MIT licensed.

[GitHub](https://github.com/Aimino-Tech/chatautorun-mcp) · [Setup](https://github.com/Aimino-Tech/chatautorun-mcp/blob/main/README.md#quickstart) · [Issues](https://github.com/Aimino-Tech/chatautorun-mcp/issues)

<!-- mcp-name: io.github.Aimino-Tech/chatautorun-mcp -->
