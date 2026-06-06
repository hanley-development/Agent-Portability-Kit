# Roadmap

## v0.1.0 — Foundation

- Portable dataclass IR
- Source scanning for Claude/Codex/Cline/generic artifacts
- Dry-run conversion planning
- Codex/Cline/neutral emitters
- Secret scanning
- Validation
- Audit files
- Basic tests

## v0.2.0 — Stronger skill/agent conversion

- Sidecar copying for scripts/references/assets
- More precise agent-to-skill/rule classification
- Target-native metadata tuning
- Safe invocation syntax conversion

## v0.3.0 — First-class MCP engine

- Parse Codex TOML MCP configs into PortableMcpServer objects
- Parse Cline MCP JSON into PortableMcpServer objects
- Emit real config snippets with env-var mapping
- Wrapper generation using platform adapters
- Merge/diff MCP configs safely

## Deferred

- Optional same-target skill normalization mode

## v0.4.0 — Packaging

- Codex plugin packaging
- Direct Cline package layout
- Neutral exchange package
- Zip/tar output with manifests

## v1.0.0 — Stable schemas and CI matrix

- JSON schemas locked
- Windows/Linux/macOS test matrix
- Compatibility fixtures
- Reproducible plan/checksum behavior
