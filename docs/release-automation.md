# Release automation

Every push to OSS main automatically builds and tests the exact commit on Linux and Windows. A green build is BUILD ONLY; it does not authorize publishing.

## v0.2.3 / v0.2.4 package-only preview

The release owner has chosen to prioritize the Python package independently of full browser integration. The package-only path is restricted to v0.2.3 and the metadata-only registry namespace correction v0.2.4. It requires exact-commit build, security/distribution validation, real MCP SDK stdio initialization/tool discovery, clean wheel installation, and explicit owner approval. Windows/Linux signed-in acceptance and live revocation remain deferred, not PASS. No matching companion is distributed or certified by this path. Public metadata must disclose these limitations. Full integration approval remains unchanged.

Post a separate evidence comment beginning `PACKAGE-ACCEPTANCE: PASS` only after all four package gates actually pass. Include the exact project name, commit, version, literal scope `package-only-preview`, evidence and outstanding live limitations. The owner then posts a separate comment with the exact approval schema:

```text
PACKAGE-RELEASE-APPROVED
{"project":"chatautorun-mcp","commit":"FULL_SHA","version":"0.2.4","scope":"package-only-preview","evidence_url":"EXACT_EVIDENCE_COMMENT_URL","build":"PASS","security_validation":"PASS","mcp_sdk":"PASS","clean_installation":"PASS"}
```

The same owner identity, issue, exact main SHA, separate evidence and prepublish checks apply. No implicit approval, no upload of a companion. The final public hash and clean-install verification is unchanged.

## Full integration release

After satisfying all [publication checks](release.md), record a separate evidence comment on [release issue #3](https://github.com/Aimino-Tech/chatautorun-mcp/issues/3). Begin with `RELEASE-ACCEPTANCE: PASS` on its own line. Include the full MCP commit SHA, package version, exact companion ZIP SHA256 and links to signed-in Linux/Windows live results, revocation results, three matching clean companion receipts and stage logs, platform/security/distribution review and public setup checks. Keep secrets and private conversation contents out of public evidence. Do not mark an incomplete report PASS.

After reviewing the evidence, the release owner (GitHub account xdnaimino) posts a **new** comment on issue #3 as plain text, without code fences. Replace all placeholders with qualified values:

```
RELEASE-APPROVED
{
  "project": "chatautorun-mcp",
  "commit": "FULL_40_CHARACTER_COMMIT_SHA",
  "version": "0.2.3",
  "companion_sha256": "FULL_64_CHARACTER_SHA256",
  "evidence_url": "https://github.com/Aimino-Tech/chatautorun-mcp/issues/3#issuecomment-REPORT_ID",
  "linux_live": "PASS",
  "windows_live": "PASS",
  "revocation": "PASS",
  "three_clean_companion_receipts": "PASS",
  "security_and_distribution": "PASS",
  "public_setup_links": "PASS"
}
```

Owner approval is recorded separately; dispatch the workflow manually after approval. PyPI Trusted Publishing rejects issue_comment triggers. The approval is an attestation, not a substitute for inspecting the actual qualification logs. The gate checks the owner account, exact repository, issue, release SHA, version, separate evidence comment and companion hash. It rejects stale main and incomplete gates, runs fresh Linux and Windows builds/tests, rechecks approval immediately before publishing, refuses an already published version and uses the existing PyPI trusted publisher.

Required publication step: Run workflow on main with publish=true and acceptance_evidence set to the exact owner approval comment URL. With publish=false it only builds. Do not pass a HOLD report or generic issue link.

The final verify job checks both published file hashes and installs from public PyPI in a fresh virtual environment. This verifies package distribution and CLI startup, not signed-in live browser acceptance. Perform the documented public-install live check separately. A failure after upload must be investigated without blindly retrying publication.

If main advances before publication, qualify and approve the new exact commit. Freeze main during final qualification if necessary. The new distribution requires a matching PyPI pending publisher for chatautorun-mcp. The old sb11-local-mcp PyPI project was removed after verified migration. Use the existing chatautorun-mcp trusted publisher for the namespace correction.
