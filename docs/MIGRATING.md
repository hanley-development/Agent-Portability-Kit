# Migration Guide

## v0.2 to v0.3

- MCP configuration files now produce one typed server per entry.
- Inline secret-bearing environment values become deterministic variable
  requirements in `env` mode or are omitted in `withhold` mode.
- MCP-only conversion no longer generates unrelated Codex guidance.
- Generated headers no longer contain dates, improving reproducibility.

## Schema compatibility

Portable v1 readers reject unknown major versions. Compatible minor-version
migrations are applied in memory and never rewrite source files.
