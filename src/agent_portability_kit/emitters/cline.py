from __future__ import annotations

import json

from ..models import (
    ArtifactKind,
    Compatibility,
    GeneratedFile,
    McpTransport,
    PortableArtifact,
    PortableMcpServer,
    SourcePlatform,
    Target,
)
from ..utils.names import slugify, unique_name
from .common import emit_skill_sidecars, render_rule_content, render_skill


def emit_cline(
    artifacts: list[PortableArtifact],
    discovered_skill_names: set[str],
    mcp_servers: list[PortableMcpServer] | None = None,
) -> list[GeneratedFile]:
    files: list[GeneratedFile] = []
    used_skill_names: set[str] = {slugify(a.name) for a in artifacts if a.source_platform == SourcePlatform.CLINE and a.kind in {ArtifactKind.SKILL, ArtifactKind.AGENT}}
    used_rule_names: set[str] = {slugify(a.name) for a in artifacts if a.source_platform == SourcePlatform.CLINE and a.kind == ArtifactKind.RULE}
    mcp: list[PortableArtifact] = []
    for artifact in artifacts:
        compat = artifact.compatibility.get(Target.CLINE.value)
        if compat in {Compatibility.DELEGATION_REQUIRED, Compatibility.UNSUPPORTED}:
            continue
        if artifact.source_platform == SourcePlatform.CLINE:
            # Source-native Cline files are already in their target location.
            # Native target files are not normalized unless same-target mode is added.
            continue
        if artifact.kind == ArtifactKind.SKILL:
            base_name = f"agent-{artifact.name}" if artifact.metadata.get("original_kind") == ArtifactKind.AGENT.value else artifact.name
            name = unique_name(slugify(base_name), used_skill_names)
            content = render_skill(artifact, name, Target.CLINE, discovered_skill_names)
            skill_dir = f".cline/skills/{name}"
            files.append(GeneratedFile(path=f"{skill_dir}/SKILL.md", content=content, artifact_name=artifact.name, artifact_kind=artifact.kind, target=Target.CLINE))
            files.extend(emit_skill_sidecars(artifact, skill_dir, Target.CLINE))
        elif artifact.kind == ArtifactKind.RULE:
            name = unique_name(slugify(artifact.name or "rule"), used_rule_names)
            content = render_rule_content(artifact, Target.CLINE, discovered_skill_names)
            files.append(GeneratedFile(path=f".clinerules/{name}.md", content=content, artifact_name=artifact.name, artifact_kind=artifact.kind, target=Target.CLINE))
        elif artifact.kind == ArtifactKind.MCP_SERVER:
            mcp.append(artifact)
    typed_mcp = list(mcp_servers or [])
    if typed_mcp:
        files.append(GeneratedFile(path=".agent-portability/cline-mcp-snippets.json", content=render_cline_mcp_servers(typed_mcp), artifact_name="mcp-snippets", artifact_kind=ArtifactKind.MCP_SERVER, target=Target.CLINE))
    elif mcp:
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


def render_cline_mcp_servers(servers: list[PortableMcpServer]) -> str:
    output: dict[str, object] = {}
    for server in sorted(servers, key=lambda item: item.name):
        if server.transport != McpTransport.STDIO:
            continue
        env = dict(sorted(server.env.items()))
        env.update({name: f"${{{name}}}" for name in server.env_vars})
        entry: dict[str, object] = {
            "command": server.command,
            "args": list(server.args),
            "disabled": not server.enabled,
            "timeout": server.startup_timeout_sec,
            "autoApprove": list(server.auto_approve),
        }
        if env:
            entry["env"] = env
        output[slugify(server.name)] = entry
    return json.dumps({"mcpServers": output}, indent=2, sort_keys=True) + "\n"
