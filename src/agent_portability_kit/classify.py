from __future__ import annotations

import re

from .models import (
    ArtifactKind,
    ClassificationResult,
    Compatibility,
    PortableArtifact,
    RequirementSet,
    SourceAsset,
    Target,
)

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
ALWAYS_ON_RE = re.compile(
    r"\b(always|never|must|should|prefer|avoid|do not|don't|required|standards?|guidelines?|conventions?)\b",
    re.I,
)
WORKFLOW_RE = re.compile(
    r"\b(workflow|steps?|when you|use this|run |review|research|inspect|convert|generate|build|test|deploy|analy[sz]e)\b",
    re.I,
)


def to_portable(asset: SourceAsset) -> PortableArtifact:
    body = asset.body
    front = asset.frontmatter
    text = f"{front}\n{body}"
    requirements = RequirementSet()
    requirements.cli_tools = sorted(set(m.group(1).lower() for m in TOOL_RE.finditer(text)))
    if MCP_REFERENCE_RE.search(text) or asset.kind == ArtifactKind.MCP_SERVER:
        requirements.mcp_servers = [asset.name]
    requirements.secrets = sorted({f.marker for f in asset.secret_findings})
    classification = classify(asset)
    portable = PortableArtifact(
        kind=classification.recommended_kind,
        name=asset.name,
        source_platform=asset.platform,
        source_path=asset.path,
        description=asset.description,
        body=body,
        frontmatter=front,
        requirements=requirements,
        sidecars=asset.sidecars,
        compatibility=classification.compatibility,
        classification=classification,
        secret_findings=asset.secret_findings,
        metadata={**asset.metadata, "sha256": asset.sha256, "original_kind": asset.kind.value},
    )
    if asset.metadata.get("private_path"):
        portable.warnings.append("private_or_local_path")
    if asset.secret_findings:
        portable.warnings.append("secret_findings_present")
    return portable


def classify(asset: SourceAsset) -> ClassificationResult:
    text = f"{asset.frontmatter}\n{asset.body}"
    has_mcp = bool(MCP_REFERENCE_RE.search(text)) or asset.kind == ArtifactKind.MCP_SERVER
    has_task = bool(TASK_REFERENCE_RE.search(text))
    has_cli = bool(CLI_FALLBACK_RE.search(text))
    has_secret = bool(asset.secret_findings) or bool(asset.metadata.get("private_path"))
    has_always_on = bool(ALWAYS_ON_RE.search(text))
    has_workflow = bool(WORKFLOW_RE.search(text))
    signals = []
    if has_mcp:
        signals.append("mcp_reference")
    if has_task:
        signals.append("delegation_reference")
    if has_cli:
        signals.append("cli_fallback")
    if has_secret:
        signals.append("unsafe_content")
    if has_always_on:
        signals.append("always_on_guidance")
    if has_workflow:
        signals.append("reusable_workflow")

    if asset.kind == ArtifactKind.RULE:
        base = Compatibility.RULE_CANDIDATE
        recommended = ArtifactKind.RULE
    elif asset.kind == ArtifactKind.MCP_SERVER:
        base = Compatibility.MCP_REQUIRED
        recommended = ArtifactKind.MCP_SERVER
    elif has_task and not has_cli:
        base = Compatibility.DELEGATION_REQUIRED
        recommended = ArtifactKind.AGENT
    elif has_mcp and has_cli:
        base = Compatibility.PARTIAL
        recommended = ArtifactKind.SKILL
    elif has_mcp and not has_cli:
        base = Compatibility.MCP_REQUIRED
        recommended = ArtifactKind.SKILL
    elif asset.kind == ArtifactKind.AGENT and has_always_on and not has_workflow:
        base = Compatibility.RULE_CANDIDATE
        recommended = ArtifactKind.RULE
    elif asset.kind == ArtifactKind.AGENT and has_workflow:
        base = Compatibility.PORTABLE
        recommended = ArtifactKind.SKILL
    elif asset.kind == ArtifactKind.AGENT:
        base = Compatibility.UNSUPPORTED
        recommended = ArtifactKind.AGENT
    else:
        base = Compatibility.PORTABLE
        recommended = asset.kind

    if has_secret and base in {Compatibility.PORTABLE, Compatibility.PARTIAL, Compatibility.RULE_CANDIDATE}:
        base = Compatibility.SANITIZED_PARTIAL

    # Native source stays native for its own target, unless unsafe.
    codex = base
    cline = base
    if not has_secret and base in {Compatibility.PORTABLE, Compatibility.RULE_CANDIDATE}:
        if asset.platform.value == Target.CODEX.value and recommended in {ArtifactKind.SKILL, ArtifactKind.RULE}:
            codex = Compatibility.NATIVE
        if asset.platform.value == Target.CLINE.value and recommended in {ArtifactKind.SKILL, ArtifactKind.RULE}:
            cline = Compatibility.NATIVE
    neutral = base if base != Compatibility.NATIVE else Compatibility.PORTABLE
    reason = base.value
    return ClassificationResult(
        recommended_kind=recommended,
        signals=signals,
        compatibility={
            Target.CODEX.value: codex,
            Target.CLINE.value: cline,
            Target.NEUTRAL.value: neutral,
        },
        reason=reason,
    )
