from __future__ import annotations

import tomllib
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
    "cwd",
    "url",
    "env",
    "env_vars",
    "bearer_token_env_var",
    "enabled",
    "startup_timeout_sec",
}


def import_codex_mcp(
    path: Path,
    root: Path,
    *,
    secret_mode: str,
) -> tuple[list[PortableMcpServer], list[Diagnostic]]:
    rel = rel_posix(path, root)
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, tomllib.TOMLDecodeError) as exc:
        return [], [
            Diagnostic(
                code="mcp.codex_parse_error",
                message=str(exc),
                path=rel,
                severity="error",
            )
        ]
    entries = data.get("mcp_servers", {})
    if not isinstance(entries, dict):
        return [], [
            Diagnostic(
                code="mcp.codex_invalid_root",
                message="mcp_servers must be a table",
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
        return None, [_invalid(path, name, "MCP server entry must be a table")]
    diagnostics: list[Diagnostic] = []
    static, referenced, warnings, env_diagnostics = normalize_environment(
        name,
        raw.get("env"),
        secret_mode=secret_mode,
        path=path,
        entry=name,
    )
    diagnostics.extend(env_diagnostics)
    raw_env_vars = raw.get("env_vars", [])
    if isinstance(raw_env_vars, list):
        referenced.extend(str(value) for value in raw_env_vars)
    elif raw_env_vars is not None:
        diagnostics.append(_invalid(path, name, "env_vars must be an array"))
    unknown = unsupported_fields(raw, SUPPORTED_FIELDS)
    warnings.extend(f"unsupported_field:{field}" for field in unknown)
    try:
        command = str(raw.get("command") or "")
        url = str(raw.get("url") or "")
        transport = McpTransport.HTTP if url else McpTransport.STDIO
        server = PortableMcpServer(
            name=name,
            transport=transport,
            command=command,
            args=_string_list(raw.get("args", []), "args"),
            cwd=str(raw.get("cwd") or ""),
            url=url,
            env=static,
            env_vars=referenced,
            bearer_token_env_var=str(raw.get("bearer_token_env_var") or ""),
            enabled=bool(raw.get("enabled", True)),
            startup_timeout_sec=int(raw.get("startup_timeout_sec", 60)),
            source_platform=SourcePlatform.CODEX,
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
        code="mcp.codex_invalid_entry",
        message=message,
        path=path,
        entry=entry,
        severity="error",
    )
