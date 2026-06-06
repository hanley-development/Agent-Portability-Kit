from __future__ import annotations

from dataclasses import dataclass, field, asdict
from enum import StrEnum
from pathlib import Path
from typing import Any


class ArtifactKind(StrEnum):
    SKILL = "skill"
    AGENT = "agent"
    RULE = "rule"
    MCP_SERVER = "mcp_server"
    PACKAGE = "package"
    UNKNOWN = "unknown"


class SourcePlatform(StrEnum):
    CLAUDE = "claude"
    CODEX = "codex"
    CLINE = "cline"
    GENERIC = "generic"
    MCP = "mcp"
    UNKNOWN = "unknown"


class Target(StrEnum):
    CODEX = "codex"
    CLINE = "cline"
    NEUTRAL = "neutral"


class Compatibility(StrEnum):
    NATIVE = "native"
    PORTABLE = "portable"
    PARTIAL = "partial"
    MCP_REQUIRED = "mcp_required"
    DELEGATION_REQUIRED = "delegation_required"
    RULE_CANDIDATE = "rule_candidate"
    SANITIZED_PARTIAL = "sanitized_partial"
    UNSUPPORTED = "unsupported"


class PlanAction(StrEnum):
    CREATE = "create"
    UPDATE_GENERATED = "update_generated"
    BLOCKED = "blocked"
    SKIP = "skip"
    DELETE_STALE_GENERATED = "delete_stale_generated"


@dataclass(slots=True)
class SidecarFile:
    source_path: str
    relative_path: str
    size: int
    sha256: str
    binary: bool = False
    safety_findings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class ClassificationResult:
    recommended_kind: ArtifactKind
    signals: list[str] = field(default_factory=list)
    compatibility: dict[str, Compatibility] = field(default_factory=dict)
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["recommended_kind"] = str(self.recommended_kind)
        d["compatibility"] = {k: str(v) for k, v in self.compatibility.items()}
        return d


@dataclass(slots=True)
class SecretFinding:
    path: str
    marker: str
    line: int | None = None
    redacted_preview: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class RequirementSet:
    cli_tools: list[str] = field(default_factory=list)
    mcp_servers: list[str] = field(default_factory=list)
    secrets: list[str] = field(default_factory=list)
    platforms: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class SourceAsset:
    kind: ArtifactKind
    platform: SourcePlatform
    path: str
    name: str
    description: str = ""
    frontmatter: dict[str, Any] = field(default_factory=dict)
    body: str = ""
    sidecars: list[SidecarFile] = field(default_factory=list)
    secret_findings: list[SecretFinding] = field(default_factory=list)
    sha256: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def has_secret_findings(self) -> bool:
        return bool(self.secret_findings)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["kind"] = str(self.kind)
        d["platform"] = str(self.platform)
        return d


@dataclass(slots=True)
class PortableArtifact:
    kind: ArtifactKind
    name: str
    source_platform: SourcePlatform
    source_path: str
    description: str = ""
    body: str = ""
    frontmatter: dict[str, Any] = field(default_factory=dict)
    sidecars: list[SidecarFile] = field(default_factory=list)
    requirements: RequirementSet = field(default_factory=RequirementSet)
    compatibility: dict[str, Compatibility] = field(default_factory=dict)
    classification: ClassificationResult | None = None
    warnings: list[str] = field(default_factory=list)
    secret_findings: list[SecretFinding] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["kind"] = str(self.kind)
        d["source_platform"] = str(self.source_platform)
        d["compatibility"] = {k: str(v) for k, v in self.compatibility.items()}
        if self.classification:
            d["classification"] = self.classification.to_dict()
        return d


@dataclass(slots=True)
class GeneratedFile:
    path: str
    content: str
    artifact_name: str
    artifact_kind: ArtifactKind
    target: Target
    action: PlanAction = PlanAction.CREATE
    reason: str = ""
    binary: bool = False
    copy_source_path: str = ""
    sha256: str = ""
    size: int = 0

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["artifact_kind"] = str(self.artifact_kind)
        d["target"] = str(self.target)
        d["action"] = str(self.action)
        d.pop("content", None)
        return d


@dataclass(slots=True)
class ConversionPlan:
    source_root: str
    targets: list[Target]
    mode: str
    artifacts: list[PortableArtifact] = field(default_factory=list)
    files: list[GeneratedFile] = field(default_factory=list)
    skipped: list[dict[str, Any]] = field(default_factory=list)
    secret_findings: list[SecretFinding] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_root": self.source_root,
            "targets": [str(t) for t in self.targets],
            "mode": self.mode,
            "artifacts": [a.to_dict() for a in self.artifacts],
            "files": [f.to_dict() for f in self.files],
            "skipped": self.skipped,
            "secret_findings": [s.to_dict() for s in self.secret_findings],
            "warnings": self.warnings,
            "errors": self.errors,
        }


@dataclass(slots=True)
class ValidationResult:
    ok: bool = True
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def add_error(self, msg: str) -> None:
        self.ok = False
        self.errors.append(msg)

    def add_warning(self, msg: str) -> None:
        self.warnings.append(msg)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class RunResult:
    plan: ConversionPlan
    validation: ValidationResult
    wrote_files: list[str] = field(default_factory=list)
    deleted_files: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "plan": self.plan.to_dict(),
            "validation": self.validation.to_dict(),
            "wrote_files": self.wrote_files,
            "deleted_files": self.deleted_files,
        }


def normalize_path(path: str | Path) -> str:
    return str(Path(path)).replace("\\", "/")
