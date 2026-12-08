Send prompts to an authorized ChatGPT Web conversation and receive the corresponding rendered assistant answers from a local agent.

ChatAutoRun MCP connects a local AI agent to an explicitly authorized ChatGPT Web conversation through a matching browser extension. Send individual prompts or ordered batches, track job status and retrieve correlated assistant responses from your agent's workspace. Requires Python 3.11+, Chrome 120+, a compatible MCP client, your own ChatGPT access and the matching MCP-enabled Chrome extension. OpenCode setup is documented for Windows and Linux.

The local bridge uses stdio and authenticated native messaging; there is no separate hosted Aimino gateway for this workflow. Answer retrieval is a visible DOM capture for MCP-submitted jobs, not a provider-authenticated API result. Completion-only tools return metadata. Follow applicable provider terms. Independent of OpenAI.

<!-- mcp-name: io.github.aimino-tech/chatautorun-mcp -->
