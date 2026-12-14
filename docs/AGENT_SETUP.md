# Install ChatAutoRun MCP — agent setup

Follow these steps on the user's own Windows or Linux computer, under the same OS user as Chrome. Do not silently install browser extensions, grant MCP access or replace existing MCP settings. Ask the user to explicitly enable or block the Chrome-profile grant in Chrome. Never extract credentials, cookies or runtime keys.

1. Check Python 3.11+ and Chrome 120+. Confirm that the user has the matching MCP-enabled Chrome companion. The v0.2.4 package-only preview contains the Python server only; do not assume the browser-only extension is compatible. If the companion is missing, report that prerequisite and stop before claiming a live connection.
2. Follow [quickstart.md](quickstart.md) to install the canonical chatautorun-mcp distribution into a persistent virtual environment (or current main from source before publication). Run chatautorun-install (Windows: chatautorun-install.exe). Do not use a temporary uvx environment for the native host registration. The legacy downloadable release uses the sb11 command names.
3. Merge the installer's absolute executable path and runtime/actor arguments into the existing MCP client configuration using [clients.md](clients.md). Preserve unrelated servers. Restart or reload the MCP client if required.
4. Ask the user to select **Allow all chats** once in the matching companion, if they want profile-wide access. Do not silently enable it. Use list_chats to discover open chats; the target conversation_id remains explicit for every submission. Optional GitHub repository access is configured by the user in ChatGPT, not by this installer.
5. Initialize MCP, list tools, then call get_status. Require gateway_connected=true, can_submit=true and response_capture_available=true before submitting a prompt.
6. With the user's authorization, send one harmless synthetic test using send_and_get_response, the selected conversation ID, a fresh request ID and a reasonable timeout. Example prompt: Reply with MCP WORKS only. Verify the correlated answer exactly. If uncertain, reconcile the original request rather than creating a duplicate.
7. Report whether server installation, tool discovery, browser approval and live round-trip each passed. If something fails, report the exact blocker. See [troubleshooting](../mcp_contract/local/README.md).

Do not change unrelated browser permissions or disable security protections. Do not mark the setup successful merely because the MCP process starts.
