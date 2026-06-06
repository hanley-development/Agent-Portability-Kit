# Portability Model

All source assets are imported into neutral portable artifacts before emission.

Source formats:

- Claude-style `.claude/skills`, `.claude/agents`, `.claude/contexts`, `CLAUDE.md`
- Codex `.agents/skills`, `AGENTS.md`, `.codex/config.toml`
- Cline `.cline/skills`, `.clinerules`, `.cline/mcp.json`
- Generic `GEMINI.md`, `README.agent.md`, MCP JSON files

The converter avoids direct pairwise transforms. It uses:

```text
source importer -> PortableArtifact -> target emitter
```
