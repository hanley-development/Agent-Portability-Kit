# Next Steps

This file is the working implementation plan for the next Codex/Cline development passes.

## Immediate goal

Move the project from **v0.1.0 foundation** to **v0.2.0 useful converter**.

v0.2.0 should make skill/rule conversion materially better while keeping the core architecture stable.

## Before editing

Run these commands from the repo root:

```bash
python -m pip install -e .
python -m compileall -q src tests
python -m unittest discover -s tests -v
apk scan --source tests/fixtures/claude_project
apk convert --source tests/fixtures/claude_project --target both --mode dry-run
```

If any command fails, fix the baseline before adding features.

## v0.2.0 task order

### 1. Sidecar copying

Goal: when a skill has supporting files, copy safe sidecars to the target skill folder.

Source sidecars to support:

```text
scripts/
references/
assets/
```

Target behavior:

```text
Codex: .agents/skills/{skill}/scripts|references|assets
Cline: .cline/skills/{skill}/scripts|references|assets
Neutral: portable-output/skills/{skill}/scripts|references|assets
```

Rules:

- Do not copy files above `--max-sidecar-bytes` once that option exists.
- Do not copy ignored/private/secret-bearing files.
- Do not copy generated files as source unless `--include-generated-source` is set.
- Preserve relative paths inside sidecar directories.
- Add generated files to the plan before writing.
- Add tests with a fixture skill that has scripts and references.

Acceptance criteria:

```bash
python -m unittest discover -s tests -v
apk convert --source tests/fixtures/claude_project --target both --mode dry-run
```

Dry-run should show planned sidecar files. Generate should write them without overwriting user-authored files.

### 2. Stronger classification

Goal: improve `classify.py` so conversion quality is explicit and predictable.

Add or refine compatibility states:

```text
native
portable
partial
mcp_required
delegation_required
rule_candidate
sanitized_partial
unsupported
```

Classification signals:

- MCP references
- CLI fallback references
- Claude subagent/task/delegation references
- secret-bearing content
- local/private paths
- always-on guidance language
- target-native source files

Rules:

- Prefer `partial` over incorrectly claiming `portable`.
- Treat always-on behavioral guidance as `rule_candidate`.
- Treat procedural reusable workflows as skills.
- Agents should become skills only when they describe reusable workflows.

Acceptance criteria:

- Add fixture files covering at least one MCP-only skill, one partial skill with CLI fallback, one rule-like file, and one delegation-only agent.
- Tests assert expected classifications.

### 3. Frontmatter normalization

Goal: emit target-native frontmatter instead of copying source-specific metadata blindly.

Common rules:

- Preserve `name` and `description` when safe.
- Remove Claude-specific fields from Codex/Cline output unless preserved as comments/reference metadata.
- Remove secret-bearing metadata.
- Descriptions should be concise and useful for implicit activation.

Codex rules:

```yaml
---
name: skill-name
description: Clear trigger-focused description.
---
```

Cline rules:

```yaml
---
name: skill-name
description: Clear trigger-focused description under 1024 characters.
---
```

Cline-specific validation:

- `name` must exactly match the skill directory name.
- description should stay under 1024 characters.

Acceptance criteria:

- Tests assert invalid Cline names are normalized or rejected.
- Tests assert Claude-specific fields are stripped from generated SKILL.md.

### 4. Invocation syntax conversion

Goal: convert skill references according to the target.

Rules:

| Source | Codex target | Cline target | Neutral target |
|---|---|---|---|
| `/skill-name` | `$skill-name` | `/skill-name` | `skill-name skill` |
| `$skill-name` | `$skill-name` | `/skill-name` | `skill-name skill` |

Safety:

- Only convert references matching discovered skill names.
- Never convert filesystem paths, URLs, API routes, or command flags.

Acceptance criteria:

- Add tests for slash commands, URLs, paths, and unknown slash tokens.

### 5. Same-target normalization mode

Goal: optionally clean/normalize Codex-to-Codex or Cline-to-Cline files without round-tripping into weird duplicates.

Potential CLI:

```bash
apk convert --source . --target codex --include skills --mode dry-run --same-target normalize
```

Default behavior should still avoid using generated files as source unless explicitly requested.

Acceptance criteria:

- Existing generated output is not re-imported by default.
- Native target files are either skipped or normalized only when requested.

## v0.3.0 preview: MCP engine

After v0.2.0, focus on MCP.

Tasks:

1. Parse Codex TOML MCP configs into `PortableMcpServer` objects.
2. Parse Cline MCP JSON into `PortableMcpServer` objects.
3. Detect inline secrets and replace them with env-var references.
4. Emit Codex TOML snippets.
5. Emit Cline MCP JSON snippets.
6. Generate wrappers via `adapters/wrappers.py`, not direct OS-specific code in the core.
7. Preserve legacy `mcp_envkit.py` behavior through a clean importer/emitter path.

## v0.4.0 preview: packaging

Tasks:

1. Build full Codex plugin packages.
2. Build direct Cline package output.
3. Build neutral exchange packages.
4. Include manifest, checksums, and validation report in each package.

## Definition of done for any task

Every task must include:

- code change
- fixture or test update
- passing tests
- dry-run output still safe
- generated output marked as generated
- no raw secret leaks
- updated docs if behavior changed

## Good first Codex task

Use this prompt in Codex:

```text
Read AGENTS.md, README.md, NEXT_STEPS.md, ROADMAP.md, and MANIFEST.md. Run the tests. Then implement NEXT_STEPS.md task 1: sidecar copying for scripts/references/assets. Keep the core cross-platform and pure Python. Add fixtures and tests. Do not weaken overwrite protection or secret detection.
```
