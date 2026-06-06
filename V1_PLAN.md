# Agent Portability Kit v1 Release Plan

This document is the authoritative release plan from v0.2.0 to v1.0.0.
`ROADMAP.md` summarizes the milestones. `NEXT_STEPS.md` contains only the
active milestone's implementation queue.

## Product contract

Agent Portability Kit is a deterministic, repository-local portability
compiler:

```text
source importers -> portable IR -> target emitters -> validation -> safe writer
```

The stable v1 contract covers repository directories and validated zip/tar
archives. It emits Codex, Cline, and neutral output plus verified Python and
plugin/package artifacts. Home-directory discovery is experimental and
read-only. Global configuration writes and publishing always require separate
explicit approval.

## Invariants

- Python 3.11+ and standard-library-first core.
- Dry-run is the default.
- Source files and global configuration are never modified by conversion.
- User-authored files require exact-path overwrite approval.
- Raw secrets never enter portable models, generated output, audit output,
  diagnostics, exceptions, or archives.
- Repository-relative paths use POSIX form in models, plans, and manifests.
- Generated content, plans, manifests, and archives are deterministic.
- Platform-specific behavior is isolated under `adapters/`.

## v0.3.0 - First-class MCP engine

### Objective

Convert individual Codex and Cline MCP server entries through a typed,
secret-safe portable representation.

### Deliverables

- Typed `PortableMcpServer` with exclusive stdio and HTTP transport shapes.
- Typed inventory containing artifacts, MCP servers, and per-entry diagnostics.
- Codex TOML and Cline JSON importers that isolate malformed sibling entries.
- Deterministic `env` and `withhold` secret normalization without reading the
  host environment.
- Target-native Codex, Cline, and neutral MCP emitters.
- Adapter-only wrappers that validate variables without loading implicit files
  or printing values.
- Add/unchanged/conflict/unsupported merge planning without config mutation.
- MCP-only conversion that does not generate unrelated rule or guidance files.

### Acceptance gate

- Model, schema, importer, normalization, emitter, conflict, and regression
  tests pass.
- Both MCP fixture dry runs produce valid target-native snippets.
- Secret canaries are absent from every model and generated/audit file.
- Repeated runs produce identical portable and generated MCP content.

## v0.4.0 - Portable packaging and archives

### Objective

Build and consume deterministic, reviewable portability packages.

### Deliverables

- Codex plugin, Cline layout, and neutral package builders.
- Deterministic zip and tar archives with normalized metadata and checksums.
- Validated archive input extracted only to tool-owned temporary directories.
- Rejection of traversal, absolute/drive/UNC paths, links, duplicate
  destinations, excessive member counts, expanded-size violations, and
  suspicious compression ratios.
- Package verification by rescanning output and comparing manifests.

### Acceptance gate

- Two independent builds of the same package have identical hashes.
- Adversarial archive fixtures are rejected with stable diagnostics.
- Every emitted package can be rescanned and its manifest verified.

## v0.5.0 - Deterministic contracts and schemas

### Objective

Make portable objects and output reproducibility enforceable public contracts.

### Deliverables

- Versioned schemas with `$id`, required fields, explicit unions, and closed
  known objects.
- Unknown schema majors rejected; compatible v1 minor inputs migrated on read.
- Runtime model validation and schema/model conformance tests without a
  mandatory third-party validator.
- Canonical JSON, newline, ordering, collision, path, and hashing rules.
- Timestamps confined to non-reproducible run metadata.
- One version source used by Python, CLI, plugins, manifests, and packages.
- Tracked bytecode removed and repository ignore policy established.
- `docs/SCHEMA_POLICY.md`.

### Acceptance gate

- Canonical plans, files, manifests, and archives compare byte-for-byte.
- Schema/model conformance and supported migration tests pass.
- Verification commands leave a clean worktree.

## v0.6.0 - Compatibility completeness

### Objective

Define and test the supported conversion surface and all known information loss.

### Deliverables

- Claude, Codex, Cline, generic, mixed, malformed, secret-bearing, and
  cross-platform fixture corpus.
- Explicit opt-in same-target normalization; preserve-native remains default.
- Capability and loss reports for partial or unsupported fields.
- Neutral round-trip and schema migration coverage.
- `docs/COMPATIBILITY.md`.

### Acceptance gate

- Every documented mapping has a fixture test.
- Every unsupported field produces a stable loss or diagnostic record.
- Same-target behavior is unchanged unless explicitly enabled.

## v0.7.0 - Stable CLI and policy UX

### Objective

Provide automation-safe command and policy contracts.

### Deliverables

- Stable exit codes, JSON envelopes, diagnostic codes, and stream behavior.
- `validate`, `diff`, and `explain` workflows.
- Strict repository policy file for excludes, limits, secret mode,
  normalization, archive limits, and exact overwrite approvals.
- Documented CLI-over-policy precedence.
- No prompts in automation mode.

### Acceptance gate

- Golden CLI tests cover successful, warning, validation, and usage outcomes.
- Unknown policy keys and invalid values fail with stable diagnostics.
- Human and JSON output describe the same plan decisions.

## v0.8.0 - Distribution and security

### Objective

Produce verified release artifacts without granting publication capability.

### Deliverables

- Isolated wheel and sdist build/install tests.
- Deterministic Codex, Cline, and neutral bundles.
- Adversarial tests for archives, malformed configs, secrets, collisions,
  oversized input, and wrappers.
- Dependency, integrity, provenance, and checksum manifests using approved
  tooling or standard-library fallbacks.
- Build-only release automation; publishing remains separately approved.
- `docs/SECURITY.md` and `docs/RELEASING.md`.

### Acceptance gate

- Every artifact installs, executes, or rescans successfully as applicable.
- Checksums and provenance match the built files.
- No known critical or high-severity safety defect remains open.

## v0.9.0 - Release candidate

### Objective

Freeze and validate candidate v1 public contracts.

### Deliverables

- Frozen candidate schemas, CLI contracts, policy format, and package layouts.
- Windows, Linux, and macOS CI on Python 3.11 through 3.13.
- Clean install, upgrade, migration, archive round-trip, and package execution
  tests.
- Explicit scan, conversion, and archive resource limits.
- End-to-end tutorials and migration notes.

### Acceptance gate

- Full platform matrix passes from clean environments.
- Reproducibility evidence is attached to the release candidate.
- Public documentation contains no planned feature described as current.

## v1.0.0 - Stable release

### Objective

Publish the stable portability compiler contracts.

### Deliverables

- Schema major v1 and semantic compatibility guarantees.
- Reproducibility evidence for plans, files, manifests, and archives.
- Threat model, compatibility matrix, schema policy, release process, support
  policy, and migration guidance.
- Verified wheel, sdist, and target package artifacts.

### Release gate

- Every prior milestone acceptance gate passes.
- Version metadata and release notes agree.
- Repository is clean after verification.
- Tagging and publication occur only as separately approved actions.

## Milestone rollover

When a milestone is released:

1. Record completed behavior in `CHANGELOG.md`.
2. Update current-version claims in `README.md`, `MANIFEST.md`, and package
   metadata.
3. Replace `NEXT_STEPS.md` with the next milestone's detailed task queue.
4. Keep completed milestone detail here as the durable release history.
