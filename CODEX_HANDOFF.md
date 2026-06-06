# Codex Handoff

This file is the quick-start context for opening the repo in Codex.

## One-line context

Agent Portability Kit is a Python CLI and Codex skill/plugin skeleton for converting AI-agent assets — skills, agents, rules/context, MCP configs, and package metadata — into Codex, Cline, or neutral portable output.

## What to do first

From the repo root:

```bash
python -m pip install -e .
python -m compileall -q src tests
python -m unittest discover -s tests -v
apk scan --source .
```

## First Codex prompt

```text
Read AGENTS.md, README.md, NEXT_STEPS.md, ROADMAP.md, and MANIFEST.md. Run the test suite. Do not edit files yet. Explain the architecture and propose the smallest safe implementation plan for NEXT_STEPS.md task 1.
```

## Second Codex prompt

```text
Implement NEXT_STEPS.md task 1: sidecar copying for scripts/references/assets. Add fixtures and tests. Preserve dry-run default, overwrite protection, and secret withholding. Run tests and summarize changed files.
```

## Current milestone

v0.1.0 exists and works as a foundation.

v0.2.0 should focus on:

1. sidecar copying
2. stronger classification
3. frontmatter normalization
4. safe invocation syntax conversion
5. optional same-target normalization

## Expected repo behavior

The tool should never silently mutate source files or global config. All conversion should be planned first and written only in generate mode.
