# Release automation

Every push to OSS main automatically builds and tests the exact commit on Linux and Windows. A green build is BUILD ONLY; it does not authorize publishing.

After satisfying all [publication checks](release.md), record a separate evidence comment on [release issue #3](https://github.com/Aimino-Tech/chatautorun-mcp/issues/3). Begin with `RELEASE-ACCEPTANCE: PASS` on its own line. Include the full MCP commit SHA, package version, exact companion ZIP SHA256 and links to signed-in Linux/Windows live results, revocation results, three matching clean companion receipts and stage logs, platform/security/distribution review and public setup checks. Keep secrets and private conversation contents out of public evidence. Do not mark an incomplete report PASS.

After reviewing the evidence, the release owner (GitHub account xdnaimino) posts a **new** comment on issue #3 as plain text, without code fences. Replace all placeholders with qualified values:

```
RELEASE-APPROVED
{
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

This one explicit owner approval triggers the workflow automatically. The approval is an attestation, not a substitute for inspecting the actual qualification logs. The gate checks the owner account, exact repository, issue, release SHA, version, separate evidence comment and companion hash. It rejects stale main and incomplete gates, runs fresh Linux and Windows builds/tests, rechecks approval immediately before publishing, refuses an already published version and uses the existing PyPI trusted publisher.

Manual fallback: Run workflow on main with publish=true and acceptance_evidence set to the exact owner approval comment URL. With publish=false it only builds. Do not pass a HOLD report or generic issue link.

The final verify job checks both published file hashes and installs from public PyPI in a fresh virtual environment. This verifies package distribution and CLI startup, not signed-in live browser acceptance. Perform the documented public-install live check separately. A failure after upload must be investigated without blindly retrying publication.

If main advances before publication, qualify and approve the new exact commit. Freeze main during final qualification if necessary. No changes to PyPI publisher configuration are required.
