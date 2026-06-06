from __future__ import annotations

import json

from ..models import ArtifactKind, GeneratedFile, PortableArtifact, Target, SourcePlatform
from ..utils.names import slugify, unique_name
from .common import render_rule_content, render_skill


def emit_cline(artifacts: list[PortableArtifact], discovered_skill_names: set[str]) -> list[GeneratedFile]:
    files: list[GeneratedFile] = []
    used_skill_names: set[str] = {slugify(a.name) for a in artifacts if a.source_platform == SourcePlatform.CLINE and a.kind in {ArtifactKind.SKILL, ArtifactKind.AGENT}}
    used_rule_names: set[str] = {slugify(a.name) for a in artifacts if a.source_platform == SourcePlatform.CLINE and a.kind == ArtifactKind.RULE}
    mcp: list[PortableArtifact] = []
    for artifact in artifacts:
        if artifact.source_platform == SourcePlatform.CLINE:
            # Source-native Cline files are already in their target location.
            # v0.1 avoids rewriting user-authored native target files by default.
            continue
        if artifact.kind == ArtifactKind.SKILL:
            name = unique_name(slugify(artifact.name), used_skill_names)
            content = render_skill(artifact, name, Target.CLINE, discovered_skill_names)
            files.append(GeneratedFile(path=f".cline/skills/{name}/SKILL.md", content=content, artifact_name=artifact.name, artifact_kind=artifact.kind, target=Target.CLINE))
        elif artifact.kind == ArtifactKind.AGENT:
            name = unique_name(slugify(f"agent-{artifact.name}"), used_skill_names)
            content = render_skill(artifact, name, Target.CLINE, discovered_skill_names)
            files.append(GeneratedFile(path=f".cline/skills/{name}/SKILL.md", content=content, artifact_name=artifact.name, artifact_kind=artifact.kind, target=Target.CLINE))
        elif artifact.kind == ArtifactKind.RULE:
            name = unique_name(slugify(artifact.name or "rule"), used_rule_names)
            content = render_rule_content(artifact, Target.CLINE, discovered_skill_names)
            files.append(GeneratedFile(path=f".clinerules/{name}.md", content=content, artifact_name=artifact.name, artifact_kind=artifact.kind, target=Target.CLINE))
        elif artifact.kind == ArtifactKind.MCP_SERVER:
            mcp.append(artifact)
    if mcp:
        files.append(GeneratedFile(path=".agent-portability/cline-mcp-snippets.json", content=render_cline_mcp_snippets(mcp), artifact_name="mcp-snippets", artifact_kind=ArtifactKind.MCP_SERVER, target=Target.CLINE))
    return files


def render_cline_mcp_snippets(mcp: list[PortableArtifact]) -> str:
    servers: dict[str, object] = {}
    for a in mcp:
        name = slugify(a.name)
        servers[name] = {
            "disabled": False,
            "timeout": 60,
            "command": "<command>",
            "args": ["<arg1>", "<arg2>"],
            "env": {"EXAMPLE_TOKEN": "${EXAMPLE_TOKEN}"},
            "_source": a.source_path,
            "_note": "Review placeholders. Secret values were not exported.",
        }
    return json.dumps({"mcpServers": servers}, indent=2, sort_keys=True) + "\n"
