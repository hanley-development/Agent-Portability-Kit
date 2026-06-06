from __future__ import annotations

import re

from .models import ArtifactKind, Compatibility, PortableArtifact, RequirementSet, SourceAsset, Target

MCP_REFERENCE_RE = re.compile(
    r"mcp__|mcp-|MCP server|MCP tool|ToolSearch.*mcp|BuildProject|RenderPreview|ExecuteSnippet|"
    r"XcodeList|RunAllTests|RunSomeTests|GetBuildLog|DocumentationSearch",
    re.I,
)
TASK_REFERENCE_RE = re.compile(r"Task\(|subagent_type|subagent.*delegat|delegate.*agent|via subagent|through subagent", re.I)
CLI_FALLBACK_RE = re.compile(
    r"CLI fallback|fallback.*CLI|xcodebuild|swift build|swift test|bash|Bash|pwsh|powershell|PowerShell|"
    r"npm|pnpm|yarn|uv|python|pytest|go test|cargo test|dotnet test|make|cmake",
    re.I,
)
TOOL_RE = re.compile(r"\b(bash|pwsh|powershell|python|uv|npm|pnpm|yarn|pytest|go|cargo|dotnet|make|cmake|git)\b", re.I)


def to_portable(asset: SourceAsset) -> PortableArtifact:
    body = asset.body
    front = asset.frontmatter
    text = f"{front}\n{body}"
    requirements = RequirementSet()
    requirements.cli_tools = sorted(set(m.group(1).lower() for m in TOOL_RE.finditer(text)))
    if MCP_REFERENCE_RE.search(text) or asset.kind == ArtifactKind.MCP_SERVER:
        requirements.mcp_servers = [asset.name]
    requirements.secrets = sorted({f.marker for f in asset.secret_findings})
    compat = classify(asset)
    portable = PortableArtifact(
        kind=asset.kind,
        name=asset.name,
        source_platform=asset.platform,
        source_path=asset.path,
        description=asset.description,
        body=body,
        frontmatter=front,
        requirements=requirements,
        compatibility={Target.CODEX.value: compat[0], Target.CLINE.value: compat[1], Target.NEUTRAL.value: Compatibility.PORTABLE},
        secret_findings=asset.secret_findings,
        metadata={**asset.metadata, "sha256": asset.sha256},
    )
    if asset.metadata.get("private_path"):
        portable.warnings.append("private_or_local_path")
    if asset.secret_findings:
        portable.warnings.append("secret_findings_present")
    return portable


def classify(asset: SourceAsset) -> tuple[Compatibility, Compatibility]:
    text = f"{asset.frontmatter}\n{asset.body}"
    has_mcp = bool(MCP_REFERENCE_RE.search(text)) or asset.kind == ArtifactKind.MCP_SERVER
    has_task = bool(TASK_REFERENCE_RE.search(text))
    has_cli = bool(CLI_FALLBACK_RE.search(text))
    has_secret = bool(asset.secret_findings) or bool(asset.metadata.get("private_path"))

    if asset.kind == ArtifactKind.RULE:
        base = Compatibility.RULE_CANDIDATE
    elif asset.kind == ArtifactKind.MCP_SERVER:
        base = Compatibility.MCP_REQUIRED
    elif has_task and not has_cli:
        base = Compatibility.DELEGATION_REQUIRED
    elif has_mcp and has_cli:
        base = Compatibility.PARTIAL
    elif has_mcp and not has_cli:
        base = Compatibility.MCP_REQUIRED
    else:
        base = Compatibility.PORTABLE

    if has_secret and base in {Compatibility.PORTABLE, Compatibility.PARTIAL, Compatibility.RULE_CANDIDATE}:
        base = Compatibility.SANITIZED_PARTIAL

    # Native source stays native for its own target, unless unsafe.
    codex = base
    cline = base
    if not has_secret:
        if asset.platform.value == Target.CODEX.value and asset.kind in {ArtifactKind.SKILL, ArtifactKind.RULE}:
            codex = Compatibility.NATIVE
        if asset.platform.value == Target.CLINE.value and asset.kind in {ArtifactKind.SKILL, ArtifactKind.RULE}:
            cline = Compatibility.NATIVE
    return codex, cline
