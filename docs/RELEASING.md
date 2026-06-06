# Releasing

Release preparation is build-only until a human explicitly approves tagging or
publication.

## Required checks

1. Confirm version metadata and release notes agree.
2. Run compilation and the complete unit suite with bytecode disabled.
3. Run Codex and Cline MCP fixture dry runs.
4. Build package archives twice and compare hashes.
5. Build wheel and sdist in an isolated environment only after build dependency
   installation is approved.
6. Install-test the wheel and inspect every package manifest.
7. Confirm secret canaries are absent from generated and audit files.
8. Confirm the worktree is clean after verification.

The release workflow must not contain package-index credentials or a publish
step. Tagging, uploading, and publishing are separate approved operations.
