from __future__ import annotations

import json

from ..models import ArtifactKind, GeneratedFile, PortableArtifact, Target
from ..utils.names import slugify, unique_name
from .common import render_rule_content, render_skill


def emit_neutral(artifacts: list[PortableArtifact], discovered_skill_names: set[str]) -> list[GeneratedFile]:
    files: list[GeneratedFile] = []
    used: set[str] = set()
    mcp_entries: list[dict[str, str]] = []
    manifest = {"schema": "agent-portability-kit/v0.1", "artifacts": [a.to_dict() for a in artifacts]}
    files.append(GeneratedFile(path="portable-output/manifest.json", content=json.dumps(manifest, indent=2, sort_keys=True), artifact_name="manifest", artifact_kind=ArtifactKind.PACKAGE, target=Target.NEUTRAL))
    for a in artifacts:
        if a.kind in {ArtifactKind.SKILL, ArtifactKind.AGENT}:
            name = unique_name(slugify(a.name), used)
            files.append(GeneratedFile(path=f"portable-output/skills/{name}/SKILL.md", content=render_skill(a, name, Target.NEUTRAL, discovered_skill_names), artifact_name=a.name, artifact_kind=a.kind, target=Target.NEUTRAL))
        elif a.kind == ArtifactKind.RULE:
            name = unique_name(slugify(a.name), used)
            files.append(GeneratedFile(path=f"portable-output/rules/{name}.md", content=render_rule_content(a, Target.NEUTRAL, discovered_skill_names), artifact_name=a.name, artifact_kind=a.kind, target=Target.NEUTRAL))
        elif a.kind == ArtifactKind.MCP_SERVER:
            mcp_entries.append({"name": a.name, "source": a.source_path, "note": "Review source for platform-specific config. Secrets withheld."})
    if mcp_entries:
        files.append(GeneratedFile(path="portable-output/mcp/mcp.json", content=json.dumps({"mcpServers": mcp_entries}, indent=2), artifact_name="mcp", artifact_kind=ArtifactKind.MCP_SERVER, target=Target.NEUTRAL))
    return files
