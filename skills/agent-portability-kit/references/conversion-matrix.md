# Conversion Matrix

| Portable kind | Codex output | Cline output | Neutral output |
|---|---|---|---|
| Skill | `.agents/skills/{name}/SKILL.md` | `.cline/skills/{name}/SKILL.md` | `portable-output/skills/{name}/SKILL.md` |
| Agent | `agent-{name}` skill | `agent-{name}` skill | skill-like neutral artifact |
| Rule/context | `.agents/AGENTS.md` | `.clinerules/{name}.md` | `portable-output/rules/{name}.md` |
| MCP server | `.agent-portability/codex-mcp-snippets.toml` | `.agent-portability/cline-mcp-snippets.json` | `portable-output/mcp/mcp.json` |
