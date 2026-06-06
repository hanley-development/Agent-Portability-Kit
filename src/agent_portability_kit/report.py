from __future__ import annotations

from collections import Counter

from .models import ArtifactKind, Compatibility, ConversionPlan, PlanAction, RunResult, ValidationResult


def render_inventory(assets: list[object]) -> str:
    lines = ["## Agent Portability Kit scan", "", f"Artifacts discovered: {len(assets)}", ""]
    counts = Counter(getattr(a, "kind").value for a in assets)
    if counts:
        lines.append("### Counts")
        lines.append("")
        for key, count in sorted(counts.items()):
            lines.append(f"- {key}: {count}")
    lines.extend(["", "### Artifacts", ""])
    for a in assets:
        lines.append(f"- `{getattr(a, 'path')}` — {getattr(a, 'platform').value}/{getattr(a, 'kind').value} `{getattr(a, 'name')}`")
    return "\n".join(lines) + "\n"


def render_plan(plan: ConversionPlan, validation: ValidationResult) -> str:
    lines = [f"## agent-portability-kit {plan.mode}", ""]
    lines.append("### Targets")
    lines.append("")
    for target in plan.targets:
        lines.append(f"- {target.value}: enabled")
    lines.append("")
    lines.append("### Results")
    lines.append("")
    counts = Counter(a.kind.value for a in plan.artifacts)
    counts["mcp_server"] += len(plan.mcp_servers)
    for kind in ["skill", "agent", "rule", "mcp_server", "package"]:
        lines.append(f"- {kind}: {counts.get(kind, 0)}")
    compat_counts = Counter()
    for a in plan.artifacts:
        for compat in a.compatibility.values():
            compat_counts[compat.value] += 1
    if compat_counts:
        lines.append("")
        lines.append("### Compatibility")
        lines.append("")
        for key, count in sorted(compat_counts.items()):
            lines.append(f"- {key}: {count}")
    lines.append("")
    lines.append("### Planned Files")
    lines.append("")
    for gf in plan.files:
        lines.append(f"- `{gf.path}` — {gf.target.value}/{gf.artifact_kind.value}, {gf.action.value}{(' (' + gf.reason + ')') if gf.reason else ''}")
    if plan.skipped:
        lines.append("")
        lines.append("### Skipped")
        lines.append("")
        for skipped in plan.skipped:
            lines.append(f"- `{skipped.get('path')}` — {skipped.get('reason')}")
    if plan.secret_findings:
        lines.append("")
        lines.append("### Secret/Private Findings")
        lines.append("")
        for finding in plan.secret_findings[:50]:
            lines.append(f"- `{finding.path}` line {finding.line}: {finding.marker} — {finding.redacted_preview}")
        if len(plan.secret_findings) > 50:
            lines.append(f"- ...and {len(plan.secret_findings)-50} more")
    lines.append("")
    lines.append("### Validation")
    lines.append("")
    lines.append(f"- Overall: {'pass' if validation.ok else 'fail'}")
    lines.append(f"- Errors: {len(validation.errors)}")
    lines.append(f"- Warnings: {len(validation.warnings)}")
    if validation.errors:
        lines.append("")
        lines.append("#### Errors")
        lines.append("")
        for err in validation.errors:
            lines.append(f"- {err}")
    if validation.warnings:
        lines.append("")
        lines.append("#### Warnings")
        lines.append("")
        for warn in validation.warnings:
            lines.append(f"- {warn}")
    lines.append("")
    lines.append("### Next Commands")
    lines.append("")
    lines.append("```bash")
    lines.append("python -m agent_portability_kit convert --source . --target both --mode generate")
    lines.append("```")
    return "\n".join(lines) + "\n"


def render_run(result: RunResult) -> str:
    lines = [render_plan(result.plan, result.validation).rstrip(), "", "### Written Files", ""]
    if result.wrote_files:
        for path in result.wrote_files:
            lines.append(f"- `{path}`")
    else:
        lines.append("- none")
    return "\n".join(lines) + "\n"
