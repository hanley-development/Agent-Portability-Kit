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

## Jenkins release verification

The root `Jenkinsfile` exposes a default-disabled `BUILD_RELEASE_INTEGRITY`
parameter. When enabled, Jenkins repeats source verification on an agent labeled
`linux && python-3.13`, runs `tools/build_release_integrity.py`, and archives
`release-integrity.json`. The manifest contains sorted repository-relative
paths, file sizes, and SHA-256 hashes; it excludes generated output, caches,
virtual environments, archives, and itself.

The Jenkins pipeline must not contain package-index credentials, dependency
installation, or a publish step. Tagging, uploading, and publishing are
separate approved operations. SCM webhook and multibranch triggers are
configured on the Jenkins controller, not in the repository.
