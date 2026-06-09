# Agent Portability Kit v1 Release Train Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver the approved v0.3.0 through v1.0.0 release train while preserving deterministic, secret-safe, repository-local conversion.

**Architecture:** Keep source discovery separate from source-specific importers, normalize into typed portable models, emit target-native files, validate the complete plan, and write only approved repository-local paths. Add packaging, schemas, policy, and release tooling as isolated subsystems around that compiler pipeline.

**Tech Stack:** Python 3.11+ standard library, `unittest`, `dataclasses`, `tomllib`, `json`, `zipfile`, `tarfile`, `pathlib`, Jenkins Pipeline.

---

### Task 1: Canonical documentation and repository hygiene

**Files:**
- Create: `V1_PLAN.md`
- Create: `.gitignore`
- Modify: `README.md`
- Modify: `ROADMAP.md`
- Modify: `NEXT_STEPS.md`
- Modify: `AGENTS.md`
- Modify: `MANIFEST.md`
- Remove from tracking: all `__pycache__/` and `*.pyc`

- [ ] Write the approved release train into `V1_PLAN.md`.
- [ ] Make each existing document own one concern and link to `V1_PLAN.md`.
- [ ] Ignore Python caches, build output, virtual environments, and generated audit/package directories.
- [ ] Verify `git ls-files` reports no Python bytecode.
- [ ] Run compilation and tests with `PYTHONDONTWRITEBYTECODE=1`.

### Task 2: Typed MCP models and inventory

**Files:**
- Modify: `src/agent_portability_kit/models.py`
- Modify: `src/agent_portability_kit/schemas/portable_mcp.schema.json`
- Create: `tests/test_mcp_models.py`

- [ ] Write failing tests for valid stdio/HTTP servers, invalid mixed transports,
  secret-bearing static environment rejection, deterministic serialization, and
  typed inventory diagnostics.
- [ ] Run `python -m unittest tests.test_mcp_models -v` and confirm failures are
  caused by missing types.
- [ ] Add `McpTransport`, transport-specific settings, `PortableMcpServer`,
  `Diagnostic`, and `SourceInventory`.
- [ ] Align the MCP schema with the model and exclusive transport shapes.
- [ ] Run the focused and full test suites.

### Task 3: MCP importers and normalization

**Files:**
- Create: `src/agent_portability_kit/importers/codex_mcp.py`
- Create: `src/agent_portability_kit/importers/cline_mcp.py`
- Create: `src/agent_portability_kit/mcp.py`
- Modify: `src/agent_portability_kit/scan.py`
- Create: `tests/test_mcp_importers.py`
- Create: `tests/fixtures/codex_mcp_project/.codex/config.toml`
- Create: `tests/fixtures/cline_mcp_project/.cline/mcp.json`

- [ ] Write failing importer tests for stdio, HTTP, multiple entries, malformed
  siblings, unsupported fields, env references, inline secrets, and both secret
  modes.
- [ ] Confirm focused tests fail before implementation.
- [ ] Parse each config entry independently into typed servers and diagnostics.
- [ ] Normalize secret values to deterministic variable names or withhold them
  without reading the host environment.
- [ ] Return a typed inventory while retaining `discover_source_assets()` as a
  0.x compatibility wrapper.
- [ ] Run focused and full suites.

### Task 4: MCP emitters, wrappers, and merge planning

**Files:**
- Modify: `src/agent_portability_kit/emitters/codex.py`
- Modify: `src/agent_portability_kit/emitters/cline.py`
- Modify: `src/agent_portability_kit/emitters/neutral.py`
- Modify: `src/agent_portability_kit/adapters/wrappers.py`
- Modify: `src/agent_portability_kit/planner.py`
- Modify: `src/agent_portability_kit/validate.py`
- Create: `tests/test_mcp_conversion.py`

- [ ] Write failing tests for target-native snippets, wrapper safety,
  add/unchanged/conflict/unsupported operations, MCP-only output, and secret
  absence.
- [ ] Confirm focused tests fail before implementation.
- [ ] Emit deterministic MCP files from typed servers.
- [ ] Remove implicit environment-file loading from wrappers.
- [ ] Add read-only merge comparison and prevent unrelated MCP-only output.
- [ ] Validate emitted TOML/JSON and secret absence.
- [ ] Run fixture dry runs and the full suite.

### Task 5: Deterministic packages and safe archives

**Files:**
- Create: `src/agent_portability_kit/packages.py`
- Create: `src/agent_portability_kit/archives.py`
- Modify: `src/agent_portability_kit/cli.py`
- Create: `tests/test_packages_archives.py`

- [ ] Write failing tests for deterministic zip/tar hashes, package manifests,
  rescan verification, traversal, links, duplicate paths, size/member limits,
  and suspicious compression ratios.
- [ ] Confirm focused tests fail before implementation.
- [ ] Build target package layouts from generated files and canonical manifests.
- [ ] Write archives with fixed timestamps, permissions, path ordering, and
  normalized separators.
- [ ] Inspect all members before extracting to a temporary directory.
- [ ] Add archive source handling and package CLI options.
- [ ] Run focused, full, and repeat-build tests.

### Task 6: Versioned schemas and deterministic contracts

**Files:**
- Create: `src/agent_portability_kit/contracts.py`
- Modify: `src/agent_portability_kit/schemas/*.json`
- Modify: `src/agent_portability_kit/emitters/common.py`
- Modify: `src/agent_portability_kit/writer.py`
- Create: `docs/SCHEMA_POLICY.md`
- Create: `tests/test_contracts.py`

- [ ] Write failing tests for schema versions, unknown-major rejection,
  compatible migrations, canonical JSON, stable hashes, and timestamp-free
  generated content.
- [ ] Confirm focused tests fail before implementation.
- [ ] Add canonical serialization, hashing, schema dispatch, and migration
  helpers.
- [ ] Version and close all known schema objects.
- [ ] Move timestamps to `run.json` only and centralize package version metadata.
- [ ] Add schema/model conformance tests and documentation.

### Task 7: Compatibility, policy, and CLI contracts

**Files:**
- Create: `src/agent_portability_kit/policy.py`
- Modify: `src/agent_portability_kit/cli.py`
- Modify: `src/agent_portability_kit/report.py`
- Create: `docs/COMPATIBILITY.md`
- Create: `tests/test_policy_cli.py`

- [ ] Write failing tests for same-target opt-in, loss records, policy parsing,
  CLI precedence, unknown keys, stable exit codes, JSON envelopes, and
  `validate`/`diff`/`explain`.
- [ ] Confirm focused tests fail before implementation.
- [ ] Add strict policy models and CLI-over-policy resolution.
- [ ] Add stable diagnostics and automation-safe command output.
- [ ] Expand fixtures and document every supported mapping.

### Task 8: Distribution, security, CI, and release candidate

**Files:**
- Create: `docs/SECURITY.md`
- Create: `docs/RELEASING.md`
- Create: `docs/MIGRATING.md`
- Create: `Jenkinsfile`
- Create: `tools/build_release_integrity.py`
- Create: `tests/test_release_artifacts.py`

- [ ] Write tests for artifact integrity, version agreement, package execution,
  secret canaries, and adversarial inputs.
- [ ] Add Windows/Linux/macOS Python 3.11-3.13 Jenkins CI on labeled native
  agents.
- [ ] Add an opt-in build-only integrity stage with no publish credentials or
  outbound upload action.
- [ ] Document threat model, release checks, support policy, and migrations.
- [ ] Build wheel/sdist only when approved build dependencies are available;
  otherwise record the exact verified blocker.

### Task 9: Final verification

- [ ] Run `python -m compileall -q src tests` with bytecode redirected or disabled.
- [ ] Run `python -m unittest discover -s tests -v`.
- [ ] Run Codex and Cline MCP fixture dry runs.
- [ ] Run package and archive reproducibility checks twice in separate roots.
- [ ] Confirm secret canaries are absent from all generated and audit files.
- [ ] Confirm `git status --short` contains only intended source/document changes.
- [ ] Compare completed behavior line-by-line with `V1_PLAN.md`.
