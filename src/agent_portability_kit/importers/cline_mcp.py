from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..mcp import normalize_environment, unsupported_fields
from ..models import (
    Diagnostic,
    McpTransport,
    PortableMcpServer,
    SourcePlatform,
)
from ..utils.files import rel_posix

SUPPORTED_FIELDS = {
    "command",
    "args",
    "env",
    "disabled",
    "timeout",
    "autoApprove",
}


def import_cline_mcp(
    path: Path,
    root: Path,
    *,
    secret_mode: str,
) -> tuple[list[PortableMcpServer], list[Diagnostic]]:
    rel = rel_posix(path, root)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        return [], [
            Diagnostic(
                code="mcp.cline_parse_error",
                message=str(exc),
                path=rel,
                severity="error",
            )
        ]
    entries = data.get("mcpServers", {}) if isinstance(data, dict) else {}
    if not isinstance(entries, dict):
        return [], [
            Diagnostic(
                code="mcp.cline_invalid_root",
                message="mcpServers must be an object",
                path=rel,
                severity="error",
            )
        ]
    servers: list[PortableMcpServer] = []
    diagnostics: list[Diagnostic] = []
    for name, raw in sorted(entries.items()):
        server, entry_diagnostics = _parse_entry(
            str(name),
            raw,
            rel,
            secret_mode=secret_mode,
        )
        diagnostics.extend(entry_diagnostics)
        if server:
            servers.append(server)
    return servers, diagnostics


def _parse_entry(
    name: str,
    raw: Any,
    path: str,
    *,
    secret_mode: str,
) -> tuple[PortableMcpServer | None, list[Diagnostic]]:
    if not isinstance(raw, dict):
        return None, [_invalid(path, name, "MCP server entry must be an object")]
    diagnostics: list[Diagnostic] = []
    static, referenced, warnings, env_diagnostics = normalize_environment(
        name,
        raw.get("env"),
        secret_mode=secret_mode,
        path=path,
        entry=name,
    )
    diagnostics.extend(env_diagnostics)
    unknown = unsupported_fields(raw, SUPPORTED_FIELDS)
    warnings.extend(f"unsupported_field:{field}" for field in unknown)
    try:
        server = PortableMcpServer(
            name=name,
            transport=McpTransport.STDIO,
            command=str(raw.get("command") or ""),
            args=_string_list(raw.get("args", []), "args"),
            env=static,
            env_vars=referenced,
            enabled=not bool(raw.get("disabled", False)),
            startup_timeout_sec=int(raw.get("timeout", 60)),
            auto_approve=_string_list(raw.get("autoApprove", []), "autoApprove"),
            source_platform=SourcePlatform.CLINE,
            source_path=path,
            warnings=warnings,
            source_metadata={"unsupported_fields": unknown} if unknown else {},
        )
    except (TypeError, ValueError) as exc:
        diagnostics.append(_invalid(path, name, str(exc)))
        return None, diagnostics
    return server, diagnostics


def _string_list(value: Any, field: str) -> list[str]:
    if not isinstance(value, list):
        raise ValueError(f"{field} must be an array")
    return [str(item) for item in value]


def _invalid(path: str, entry: str, message: str) -> Diagnostic:
    return Diagnostic(
        code="mcp.cline_invalid_entry",
        message=message,
        path=path,
        entry=entry,
        severity="error",
    )
