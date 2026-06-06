# Changelog

## v0.2.0

Added:

- safe sidecar discovery and copying for skill `scripts/`, `references/`, and `assets/`
- binary sidecar support, size limits, checksums, and exact-path overwrite approval
- structured classification signals and recommended output kinds
- delegation-only and unsupported artifact skipping
- target-native Codex and Cline frontmatter normalization
- secret-bearing skill content redaction
- expanded conversion, classification, sidecar, and overwrite tests

## v0.1.0

Foundation release.

Added:

- Python package `agent-portability-kit`
- CLI command `apk`
- scan command
- convert dry-run/generate command
- MCP-focused command shim
- package skeleton command
- portable dataclass model
- Codex, Cline, and neutral emitters
- validation
- safe writer and audit output
- fixtures and tests
- Codex skill wrapper
- Codex plugin skeleton
- legacy standalone scripts
- repo handoff docs: `AGENTS.md`, `NEXT_STEPS.md`, and `CODEX_HANDOFF.md`
