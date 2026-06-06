from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

from .classify import to_portable
from .emitters.cline import emit_cline
from .emitters.codex import emit_codex
from .emitters.neutral import emit_neutral
from .models import (
    Compatibility,
    ConversionPlan,
    GeneratedFile,
    PlanAction,
    PortableMcpServer,
    McpTransport,
    SourceAsset,
    Target,
)
from .utils.files import sha256_file


@dataclass(frozen=True, slots=True)
class McpConfigOperation:
    name: str
    operation: str
    reason: str = ""


def compare_mcp_servers(
    existing: Sequence[PortableMcpServer],
    incoming: Sequence[PortableMcpServer],
    *,
    target: str,
) -> list[McpConfigOperation]:
    existing_by_name = {server.name: server.to_dict() for server in existing}
    operations: list[McpConfigOperation] = []
    for server in incoming:
        if target == Target.CLINE.value and server.transport == McpTransport.HTTP:
            operations.append(
                McpConfigOperation(
                    name=server.name,
                    operation="unsupported",
                    reason="cline_http_transport_not_supported",
                )
            )
            continue
        current = existing_by_name.get(server.name)
        if current is None:
            operation = "add"
            reason = "server_not_present"
        elif current == server.to_dict():
            operation = "unchanged"
            reason = "server_matches"
        else:
            operation = "conflict"
            reason = "server_name_exists_with_different_settings"
        operations.append(
            McpConfigOperation(
                name=server.name,
                operation=operation,
                reason=reason,
            )
        )
    priority = {"add": 0, "unsupported": 1, "unchanged": 2, "conflict": 3}
    return sorted(
        operations,
        key=lambda item: (item.name, priority.get(item.operation, 99)),
    )


def parse_targets(target: str) -> list[Target]:
    if target == "both":
        return [Target.CODEX, Target.CLINE]
    return [Target(target)]


def build_plan(
    root: Path,
    assets: Sequence[SourceAsset],
    *,
    mcp_servers: Sequence[PortableMcpServer] | None = None,
    target: str = "both",
    include: set[str] | None = None,
    mode: str = "dry-run",
    approve_overwrite: set[str] | None = None,
) -> ConversionPlan:
    targets = parse_targets(target)
    include = include or {"skills", "agents", "rules", "mcp"}
    approve_overwrite = approve_overwrite or set()
    mcp_servers = list(mcp_servers or [])
    artifacts = []
    skipped = []
    for asset in assets:
        group = kind_to_include_group(asset.kind.value)
        if group not in include:
            skipped.append({"path": asset.path, "reason": f"excluded_by_include_filter:{group}"})
            continue
        artifact = to_portable(asset)
        artifacts.append(artifact)
        if all(
            artifact.compatibility.get(t.value) in {Compatibility.DELEGATION_REQUIRED, Compatibility.UNSUPPORTED}
            for t in targets
        ):
            skipped.append(
                {
                    "path": asset.path,
                    "reason": f"classification:{artifact.classification.reason if artifact.classification else 'unsupported'}",
                }
            )

    discovered = {a.name for a in artifacts if a.kind.value in {"skill", "agent"}}
    files: list[GeneratedFile] = []
    if Target.CODEX in targets:
        files.extend(emit_codex(artifacts, discovered, mcp_servers))
    if Target.CLINE in targets:
        files.extend(emit_cline(artifacts, discovered, mcp_servers))
    if Target.NEUTRAL in targets:
        files.extend(emit_neutral(artifacts, discovered, mcp_servers))

    resolve_duplicate_paths(files)
    apply_file_actions(root, files, approve_overwrite)
    secret_findings = [f for a in artifacts for f in a.secret_findings]
    plan = ConversionPlan(
        source_root=str(root.resolve()),
        targets=targets,
        mode=mode,
        artifacts=artifacts,
        mcp_servers=mcp_servers,
        files=files,
        skipped=skipped,
        secret_findings=secret_findings,
    )
    return plan


def kind_to_include_group(kind: str) -> str:
    return {
        "skill": "skills",
        "agent": "agents",
        "rule": "rules",
        "mcp_server": "mcp",
        "package": "packages",
    }.get(kind, "unknown")


def resolve_duplicate_paths(files: list[GeneratedFile]) -> None:
    counts: Counter[str] = Counter()
    used: set[str] = set()
    for gf in files:
        original = gf.path
        if original not in used:
            used.add(original)
            counts[original] += 1
            continue
        p = Path(original)
        stem = p.stem
        suffix = "".join(p.suffixes) or p.suffix
        parent = p.parent.as_posix()
        n = 2
        while True:
            if p.name == "SKILL.md":
                # Collision at skill directory level: suffix parent directory.
                grand = p.parent.parent.as_posix()
                base = p.parent.name
                candidate = f"{grand}/{base}-{n}/SKILL.md"
            else:
                candidate = f"{parent}/{stem}-{n}{p.suffix}"
            if candidate not in used:
                gf.path = candidate
                gf.reason = f"deduplicated_from:{original}"
                used.add(candidate)
                break
            n += 1


def apply_file_actions(root: Path, files: list[GeneratedFile], approve_overwrite: set[str]) -> None:
    root = root.resolve()
    for gf in files:
        abs_path = root / gf.path
        rel = gf.path.replace("\\", "/")
        if abs_path.exists():
            if gf.copy_source_path and gf.sha256:
                if abs_path.is_file() and sha256_file(abs_path) == gf.sha256:
                    gf.action = PlanAction.SKIP
                    gf.reason = "existing_identical_file"
                elif rel in approve_overwrite:
                    gf.action = PlanAction.UPDATE_GENERATED
                    gf.reason = "explicitly_approved_overwrite"
                else:
                    gf.action = PlanAction.BLOCKED
                    gf.reason = "existing_user_authored_file_not_overwritten"
                continue
            text = ""
            try:
                text = abs_path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                pass
            if "AUTO-GENERATED by agent-portability-kit" in text:
                gf.action = PlanAction.UPDATE_GENERATED
                gf.reason = "existing_generated_file"
            elif rel in approve_overwrite:
                gf.action = PlanAction.UPDATE_GENERATED
                gf.reason = "explicitly_approved_overwrite"
            else:
                gf.action = PlanAction.BLOCKED
                gf.reason = "existing_user_authored_file_not_overwritten"
        else:
            gf.action = PlanAction.CREATE


def parse_include(value: str | None) -> set[str]:
    if not value or value == "all":
        return {"skills", "agents", "rules", "mcp", "packages"}
    out = {part.strip().lower() for part in value.split(",") if part.strip()}
    aliases = {"skill": "skills", "agent": "agents", "rule": "rules", "context": "rules", "contexts": "rules", "server": "mcp", "servers": "mcp"}
    return {aliases.get(x, x) for x in out}
