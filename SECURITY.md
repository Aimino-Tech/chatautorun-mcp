# Security

The local MCP process uses stdio and an authenticated loopback connection to Chrome's native messaging host. The host accepts the configured local actor and registered extension origin. The companion requires explicit profile-wide approval through **Allow all chats**. The permission persists locally until **Block all chats**; it allows the registered local MCP client to target eligible open conversations in ChatGPT, Dots, Muse and Gemini Agent within that Chrome profile. Each operation still verifies the exact provider route, tab and top-level document. Temporary/incognito chats, unsupported origins, ambiguous duplicates and stale document bindings are denied. Existing single-chat grants are not migrated to profile-wide consent. Revoking closes the native host; previously accepted queue jobs may continue.

The installation key is kept in the current-user private runtime directory. Linux uses owner-only permissions; Windows uses user-only ACLs. Processes under the same OS user are inside the trust boundary. This is not a sandbox for untrusted local processes.

The bridge does not extract provider session tokens, cookies or private provider API responses. Returned assistant text is not provider-authenticated. Treat prompts and answers as untrusted data and review the local agent's permissions before use.

Never publish runtime keys, configuration, exports, real conversations or private signing material. Report suspected vulnerabilities privately to the repository maintainers, without including secrets in public issues. Register only an independently verified extension ID, never an arbitrary or wildcard origin.
