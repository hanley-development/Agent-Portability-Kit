# MCP Portability

MCP conversion must never copy raw secret values into generated config.

Use placeholders and environment variables. Generated snippets are review material, not automatically merged into user-level config.

Supported v0.1 outputs:

- Codex TOML snippets under `.agent-portability/codex-mcp-snippets.toml`
- Cline JSON snippets under `.agent-portability/cline-mcp-snippets.json`
- neutral MCP manifest under `portable-output/mcp/mcp.json`
