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


class McpTransport(StrEnum):
    STDIO = "stdio"
    HTTP = "http"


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
        d.pop("body", None)
        d.pop("frontmatter", None)
        if self.secret_findings:
            d["description"] = "Secret-bearing source content withheld."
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
        d.pop("body", None)
        d.pop("frontmatter", None)
        if self.secret_findings:
            d["description"] = "Secret-bearing source content withheld."
        if self.classification:
            d["classification"] = self.classification.to_dict()
        return d


@dataclass(slots=True)
class Diagnostic:
    code: str
    message: str
    path: str
    entry: str = ""
    severity: str = "warning"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class PortableMcpServer:
    name: str
    transport: McpTransport
    command: str = ""
    args: list[str] = field(default_factory=list)
    cwd: str = ""
    url: str = ""
    env: dict[str, str] = field(default_factory=dict)
    env_vars: list[str] = field(default_factory=list)
    bearer_token_env_var: str = ""
    enabled: bool = True
    startup_timeout_sec: int = 60
    auto_approve: list[str] = field(default_factory=list)
    source_platform: SourcePlatform = SourcePlatform.UNKNOWN
    source_path: str = ""
    warnings: list[str] = field(default_factory=list)
    source_metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.transport == McpTransport.STDIO:
            if not self.command:
                raise ValueError("stdio MCP server requires command")
            if self.url or self.bearer_token_env_var:
                raise ValueError("stdio MCP server cannot contain HTTP settings")
        elif self.transport == McpTransport.HTTP:
            if not self.url:
                raise ValueError("HTTP MCP server requires url")
            if self.command or self.args or self.cwd:
                raise ValueError("HTTP MCP server cannot contain stdio settings")
        else:
            raise ValueError(f"unsupported MCP transport: {self.transport}")
        if self.startup_timeout_sec < 0:
            raise ValueError("startup_timeout_sec must not be negative")
        for key, value in self.env.items():
            if _looks_secret_env_name(key) and not _is_env_reference(value):
                raise ValueError(f"secret-bearing static environment value is not portable: {key}")
        self.env_vars = sorted(set(self.env_vars))
        self.auto_approve = sorted(set(self.auto_approve))

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "kind": ArtifactKind.MCP_SERVER.value,
            "name": self.name,
            "transport": self.transport.value,
            "env": dict(sorted(self.env.items())),
            "env_vars": list(self.env_vars),
            "enabled": self.enabled,
            "startup_timeout_sec": self.startup_timeout_sec,
            "source_platform": self.source_platform.value,
            "source_path": normalize_path(self.source_path),
            "warnings": list(self.warnings),
        }
        if self.transport == McpTransport.STDIO:
            payload["command"] = self.command
            payload["args"] = list(self.args)
            if self.cwd:
                payload["cwd"] = normalize_path(self.cwd)
            if self.auto_approve:
                payload["auto_approve"] = list(self.auto_approve)
        else:
            payload["url"] = self.url
            if self.bearer_token_env_var:
                payload["bearer_token_env_var"] = self.bearer_token_env_var
        if self.source_metadata:
            payload["source_metadata"] = self.source_metadata
        return payload


@dataclass(slots=True)
class SourceInventory:
    assets: list[SourceAsset] = field(default_factory=list)
    mcp_servers: list[PortableMcpServer] = field(default_factory=list)
    diagnostics: list[Diagnostic] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "assets": [asset.to_dict() for asset in self.assets],
            "mcp_servers": [server.to_dict() for server in self.mcp_servers],
            "diagnostics": [diagnostic.to_dict() for diagnostic in self.diagnostics],
        }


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
    mcp_servers: list[PortableMcpServer] = field(default_factory=list)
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
            "mcp_servers": [server.to_dict() for server in self.mcp_servers],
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


def _looks_secret_env_name(name: str) -> bool:
    normalized = name.lower().replace("-", "_")
    return any(
        marker in normalized
        for marker in (
            "api_key",
            "apikey",
            "token",
            "password",
            "passwd",
            "secret",
            "private_key",
            "access_key",
            "authorization",
            "bearer",
        )
    )


def _is_env_reference(value: str) -> bool:
    return bool(
        value.startswith("${")
        and value.endswith("}")
        and value[2:-1].replace("_", "").isalnum()
    )
