# Next Steps: v0.3.0

This file is the active implementation queue for moving Agent Portability Kit
from **v0.2.0** to **v0.3.0**. The complete release train is in
[`V1_PLAN.md`](V1_PLAN.md).

## Current state

v0.2.0 is complete and includes:

- safe sidecar copying for `scripts/`, `references/`, and `assets/`
- stronger skill/agent/rule classification
- target-native frontmatter normalization
- safe invocation syntax conversion for discovered skill names
- secret withholding and overwrite protection

Same-target normalization remains deferred. It is not required for v0.3.0.

## Immediate goal

Build a first-class MCP conversion engine:

```text
Codex TOML / Cline JSON
        -> source importers
PortableMcpServer IR
        -> normalization + validation
Codex TOML / Cline JSON / neutral JSON
        -> optional adapters
platform wrapper scripts
```

The core must remain Python 3.11+, standard-library-first, deterministic, and dry-run by default.

## Before editing

Run from the repository root:

```bash
python -m compileall -q src tests
python -m unittest discover -s tests -v
apk mcp convert --source tests/fixtures/cline_project --target both --mode dry-run
```

Do not install dependencies unless explicitly approved. Python 3.11 `tomllib` is sufficient for Codex TOML parsing.

## v0.3.0 task order

### 1. Typed MCP intermediate representation

Add a dedicated `PortableMcpServer` model and align `portable_mcp.schema.json`.

Minimum fields:

```text
name
transport                  stdio or http
command / args / cwd       stdio settings
url                        HTTP setting
env                        safe static environment values
env_vars                   required environment-variable names
bearer_token_env_var       optional HTTP token variable
enabled
startup_timeout_sec
source_platform
source_path
warnings
```

Rules:

- Exactly one transport shape is valid: stdio or HTTP.
- Raw secret values must never survive normalization.
- Paths in the IR and plans use repository-relative POSIX form where applicable.
- Unknown target-specific fields are recorded as warnings or source metadata, not silently discarded.

### 2. Source-specific MCP importers

Implement importer modules under `importers/`:

```text
importers/codex_mcp.py
importers/cline_mcp.py
```

Codex importer:

- Parse `.codex/config.toml` using `tomllib`.
- Import `[mcp_servers.<name>]` entries.
- Support stdio and HTTP server settings.
- Preserve environment-variable names without resolving their values.

Cline importer:

- Parse `.cline/mcp.json` using `json`.
- Import `mcpServers` entries.
- Support command, args, env, disabled, timeout, and `autoApprove`.
- Report malformed entries individually without discarding valid sibling servers.

Scanning should create one portable server per config entry, not one opaque artifact per config file.

### 3. Secret-safe normalization

Normalize environment settings before emission:

- Keep obvious non-secret static values.
- Convert secret-bearing values to deterministic environment-variable references.
- Reuse an existing valid variable reference when present.
- Derive new names from server and key names using conservative uppercase identifiers.
- Record withholding and replacement decisions in warnings/audit output.
- Never read user, machine, process, or shell environment values during conversion.

`--secret-mode env` emits references. `--secret-mode withhold` omits unsafe settings and records warnings.

### 4. Target-native emitters

Replace placeholder MCP snippets with deterministic output from `PortableMcpServer`.

Codex:

- Emit valid `[mcp_servers.<name>]` TOML snippets.
- Include command/args/cwd/env-vars or URL/token-variable settings as applicable.

Cline:

- Emit valid `{"mcpServers": ...}` JSON.
- Preserve supported timeout, disabled, and auto-approval metadata.

Neutral:

- Emit the complete normalized MCP objects and schema version.

Generated snippets remain review artifacts under `.agent-portability/`; v0.3.0 does not directly modify user or global MCP config.

### 5. Adapter-based wrappers

Use `adapters/wrappers.py` only when a target cannot reference required environment variables directly.

Rules:

- Wrapper generation is explicit and planned before writing.
- PowerShell and POSIX shell wrappers are target adapter behavior, not importer or IR logic.
- Wrappers validate required variables without printing values.
- No registry, profile, home-directory, or global configuration changes occur.

Migrate only the safe rendering behavior from `legacy/mcp_envkit.py`. Do not migrate its environment persistence or privileged behavior into the core.

### 6. Safe merge and diff planning

Add config comparison without directly rewriting existing configs:

- Parse existing target config when present.
- Report add, unchanged, conflict, and unsupported operations.
- Require exact-path overwrite approval for any generated repository-local merged config.
- Keep direct user/global config mutation outside v0.3.0.

### 7. Fixtures, tests, and documentation

Add fixtures for:

- Codex stdio and HTTP servers
- Cline stdio servers
- multiple servers in one config
- environment references and inline secrets
- malformed sibling entries
- unsupported fields
- name collisions and deterministic output

Acceptance checks:

```bash
python -m compileall -q src tests
python -m unittest discover -s tests -v
apk mcp convert --source tests/fixtures/codex_mcp_project --target both --secret-mode env --mode dry-run
apk mcp convert --source tests/fixtures/cline_mcp_project --target both --secret-mode env --mode dry-run
```

## Deferred

- Same-target skill normalization
- Writing to `~/.codex`, Cline global storage, the registry, or shell profiles
- Persisting environment-variable values
- Starting or probing MCP servers
- Package archive generation

## Definition of done

v0.3.0 is complete when:

- Codex TOML and Cline JSON produce typed portable MCP server objects
- real target-native snippets are deterministic and validate
- raw secret values never appear in generated or audit files
- malformed entries produce actionable warnings/errors
- wrappers, when needed, are generated only through adapters
- tests cover import, normalization, emission, conflicts, and secret modes

## Milestone rollover

After v0.3.0 is released:

1. Record completed behavior in `CHANGELOG.md`.
2. Update current-version claims and package metadata.
3. Replace this file with the detailed v0.4.0 queue from `V1_PLAN.md`.
4. Do not keep completed task detail here; `V1_PLAN.md` is the durable record.

## Preferred first implementation task

```text
Read AGENTS.md, README.md, NEXT_STEPS.md, ROADMAP.md, and MANIFEST.md. Run the tests. Then implement NEXT_STEPS.md task 1 and the importer interfaces needed by task 2: add a typed PortableMcpServer IR, align its JSON schema, and add focused model/schema tests. Do not parse or emit MCP configs yet.
```
