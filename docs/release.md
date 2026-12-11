# Publication checks

This is a source-only candidate. Initialize the future public repository from the tracked snapshot (git archive), never mirror the original private history. Preserve the license. The intended release includes the existing full MCP functionality, including correlated rendered assistant-answer retrieval. Confirm platform permission, security and exact-release acceptance for the intended distribution before publication.

- Confirm the distribution repository chatautorun-mcp. Suggested About: Open-source ChatGPT Web MCP server for any local AI agent. Automate prompts and retrieve responses. Topics: mcp, mcp-server, model-context-protocol, chatgpt, chatgpt-web, chatgpt-automation, ai-agents, browser-automation, prompt-automation, local-first. Do not copy internal marketing QA.
- Validate the MCP contract independently of individual agent brands; separate client-specific certification is not a release gate. Verify the browser workflow end to end on supported platforms.
- Qualify a matching response-capture-enabled companion, verify checksum/identity, review platform permission and security, and test signed-in Windows/Linux acceptance, including send-and-get-response, FIFO, duplicate prevention and revocation.
- Install in a clean virtual environment, run the synthetic suite, build wheel/sdist and inspect metadata and files.
- Confirm PyPI project ownership, version 0.2.0, and namespace io.github.aimino-tech/chatautorun-mcp. README.pypi.md contains the ownership marker.
- Candidate launch command: uvx --from sb11-local-mcp==0.2.0 sb11-mcp. Verify with the actual published package and a standard MCP SDK stdio client. Native host installation and explicit approval are separate mandatory steps.
- server.draft.json is deliberately not a final submission. Confirm standard stdio initialization, tool discovery and invocation using a reference MCP SDK client, verify package launch arguments and repository URL, then validate the final server.json using mcp-publisher validate. Publication requires explicit approval; prefer PyPI Trusted Publishing.
- Verify exact public release asset/setup links, GitHub desktop/mobile rendering, and independent visitor comprehension. The existing browser-only demo is not MCP evidence.

No PyPI, MCP Registry, GitHub public repository or Chrome Store publication is authorized by this source change.
