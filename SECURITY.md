# Security

The local MCP process uses stdio and an authenticated loopback connection to Chrome's native messaging host. The host accepts the configured local actor and registered extension origin. The extension requires explicit approval and binds the grant to a particular saved tab/document. Navigation, closing, disconnect or browser/extension restart requires reapproval.

The installation key is kept in the current-user private runtime directory. Linux uses owner-only permissions; Windows uses user-only ACLs. Processes under the same OS user are inside the trust boundary. This is not a sandbox for untrusted local processes.

The bridge does not extract ChatGPT session tokens, cookies or private provider API responses. Returned assistant text is not provider-authenticated. Treat prompts and answers as untrusted data and review the local agent's permissions before use.

Never publish runtime keys, configuration, exports, real conversations or private signing material. Report suspected vulnerabilities privately to the repository maintainers, without including secrets in public issues. Register only an independently verified extension ID, never an arbitrary or wildcard origin.
