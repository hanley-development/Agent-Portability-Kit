from __future__ import annotations

import re
from typing import Any

from .models import Diagnostic

ENV_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
ENV_REFERENCE_RE = re.compile(r"^\$\{([A-Za-z_][A-Za-z0-9_]*)\}$")
SECRET_KEY_RE = re.compile(
    r"(?i)(api[_-]?key|token|password|passwd|secret|private[_-]?key|"
    r"access[_-]?key|client[_-]?secret|authorization|bearer)"
)


def normalize_environment(
    server_name: str,
    raw_env: Any,
    *,
    secret_mode: str,
    path: str,
    entry: str,
) -> tuple[dict[str, str], list[str], list[str], list[Diagnostic]]:
    static: dict[str, str] = {}
    required: set[str] = set()
    warnings: list[str] = []
    diagnostics: list[Diagnostic] = []
    if raw_env is None:
        return static, [], warnings, diagnostics
    if not isinstance(raw_env, dict):
        diagnostics.append(
            Diagnostic(
                code="mcp.invalid_env",
                message="MCP env must be an object",
                path=path,
                entry=entry,
                severity="error",
            )
        )
        return static, [], warnings, diagnostics
    for raw_key, raw_value in sorted(raw_env.items(), key=lambda pair: str(pair[0])):
        key = str(raw_key)
        if not ENV_NAME_RE.fullmatch(key):
            diagnostics.append(
                Diagnostic(
                    code="mcp.invalid_env_name",
                    message=f"Invalid environment variable name: {key}",
                    path=path,
                    entry=entry,
                    severity="error",
                )
            )
            continue
        value = str(raw_value)
        reference = ENV_REFERENCE_RE.fullmatch(value)
        if reference:
            required.add(reference.group(1))
            continue
        if SECRET_KEY_RE.search(key):
            warnings.append(f"secret_env_replaced:{key}")
            if secret_mode == "env":
                required.add(derive_env_name(server_name, key))
            continue
        static[key] = value
    return static, sorted(required), warnings, diagnostics


def derive_env_name(server_name: str, key: str) -> str:
    raw = f"{server_name}_{key}".upper()
    value = re.sub(r"[^A-Z0-9_]+", "_", raw)
    value = re.sub(r"_+", "_", value).strip("_")
    if not value or value[0].isdigit():
        value = f"MCP_{value}"
    return value


def unsupported_fields(
    data: dict[str, Any],
    supported: set[str],
) -> list[str]:
    return sorted(str(key) for key in data if key not in supported)
