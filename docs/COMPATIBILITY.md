# Compatibility

## Stable targets

| Artifact | Codex | Cline | Neutral |
|---|---|---|---|
| Skills | Native skill directory | Native skill directory | Portable skill |
| Rules/context | Generated project guide | Individual rule files | Portable rule |
| Agents | Skill, rule, partial, or unsupported by classification | Skill, rule, partial, or unsupported by classification | Classification record |
| MCP stdio | TOML server stanza | JSON server entry | Portable MCP object |
| MCP HTTP | TOML HTTP stanza | Unsupported with diagnostic | Portable MCP object |

## Source behavior

- Claude, Codex, Cline, and generic repository files are supported sources.
- Native target files are preserved by default.
- Same-target normalization is opt-in and remains a pre-v1 compatibility item
  until its fixture matrix is complete.
- Unsupported source fields are recorded as warnings or source metadata rather
  than silently discarded.
- Secret-bearing settings are converted to variable requirements or withheld.

Every new mapping requires a fixture and a target-specific assertion.
