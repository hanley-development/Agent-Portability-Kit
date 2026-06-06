#!/usr/bin/env python3
"""
McpEnvKit for Python.

Secret-safe helpers for generating MCP client configuration for Codex and Cline.

This is a Python port of the PowerShell McpEnvKit module. It focuses on:
- Validating MCP environment-variable names.
- Storing/checking environment variables without printing secret values.
- Generating Codex config.toml MCP stanzas that reference env var names.
- Generating Cline MCP JSON stanzas that use a wrapper script.
- Creating wrapper scripts that load env vars at runtime and launch stdio MCP servers.

Design notes:
- On Windows, persistent User/Machine variables are read/written via the registry.
- On non-Windows systems, persistent User variables are stored in ~/.mcp-envkit/env by default.
- Machine-scope persistent writes are intentionally Windows-only.
- The CLI never prints secret values unless you explicitly pass non-secret static env values that belong in generated config.
"""

from __future__ import annotations

import argparse
import getpass
import json
import os
import platform
import re
import shlex
import stat
import subprocess
import sys
import tempfile
import textwrap
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

VERSION = "1.0.0"
ENV_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
SERVER_NAME_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
DEFAULT_STARTUP_TIMEOUT_SEC = 120


class McpEnvKitError(RuntimeError):
    """Raised for user-facing McpEnvKit errors."""


@dataclass(frozen=True)
class EnvStatus:
    name: str
    in_process: bool
    in_user: bool
    in_machine: bool
    recommended_scope: str = "User"
    value_shown: bool = False


@dataclass(frozen=True)
class WrapperResult:
    name: str
    path: str
    command: str
    args: list[str]
    env_vars: list[str]
    shell: str
    value_shown: bool = False


@dataclass(frozen=True)
class ClientStanzasResult:
    name: str
    wrapper_path: str
    codex_toml: str
    cline_json: str


def is_windows() -> bool:
    return os.name == "nt"


def validate_env_name(name: str) -> str:
    if not ENV_NAME_RE.match(name or ""):
        raise McpEnvKitError(
            f"Invalid environment variable name '{name}'. Use letters, numbers, and underscores, and do not start with a number."
        )
    return name


def validate_server_name(name: str) -> str:
    if not SERVER_NAME_RE.match(name or ""):
        raise McpEnvKitError(
            f"Invalid server name '{name}'. Use letters, numbers, underscore, dot, or hyphen."
        )
    return name


def toml_string(value: str | None) -> str:
    if value is None:
        return '""'
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def toml_bare_or_quoted_key(name: str) -> str:
    if re.match(r"^[A-Za-z0-9_-]+$", name):
        return name
    return toml_string(name)


def ps_single_quoted(value: str | None) -> str:
    if value is None:
        return "''"
    return "'" + value.replace("'", "''") + "'"


def json_pretty(obj: Any) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False)


def parse_key_value(items: Sequence[str] | None, option_name: str) -> dict[str, str]:
    result: dict[str, str] = {}
    for item in items or []:
        if "=" not in item:
            raise McpEnvKitError(f"{option_name} value must be KEY=VALUE. Got: {item!r}")
        key, value = item.split("=", 1)
        validate_env_name(key)
        result[key] = value
    return result


def default_nonwindows_env_file() -> Path:
    return Path.home() / ".mcp-envkit" / "env"


def read_user_env_nonwindows(env_file: Path | None = None) -> dict[str, str]:
    path = env_file or default_nonwindows_env_file()
    if not path.exists():
        return {}
    result: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("export "):
            stripped = stripped[len("export ") :]
        if "=" not in stripped:
            continue
        key, raw_value = stripped.split("=", 1)
        key = key.strip()
        if not ENV_NAME_RE.match(key):
            continue
        try:
            value = shlex.split(raw_value, posix=True)[0] if raw_value else ""
        except ValueError:
            value = raw_value.strip().strip("'").strip('"')
        result[key] = value
    return result


def write_user_env_nonwindows(values: Mapping[str, str], env_file: Path | None = None) -> None:
    path = env_file or default_nonwindows_env_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = read_user_env_nonwindows(path)
    existing.update(values)
    lines = ["# Generated/managed by McpEnvKit Python.", "# Source this file from shells or wrapper scripts when needed."]
    for key in sorted(existing):
        validate_env_name(key)
        lines.append(f"export {key}={shlex.quote(existing[key])}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    try:
        path.chmod(stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        pass


def remove_user_env_nonwindows(names: Sequence[str], env_file: Path | None = None) -> None:
    path = env_file or default_nonwindows_env_file()
    existing = read_user_env_nonwindows(path)
    for name in names:
        existing.pop(name, None)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# Generated/managed by McpEnvKit Python.", "# Source this file from shells or wrapper scripts when needed."]
    for key in sorted(existing):
        lines.append(f"export {key}={shlex.quote(existing[key])}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    try:
        path.chmod(stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        pass


def _winreg_module():
    if not is_windows():
        raise McpEnvKitError("Windows registry environment operations are only available on Windows.")
    import winreg  # type: ignore

    return winreg


def windows_env_registry_path(target: str) -> tuple[Any, str]:
    winreg = _winreg_module()
    normalized = target.lower()
    if normalized == "user":
        return winreg.HKEY_CURRENT_USER, "Environment"
    if normalized == "machine":
        return winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"
    raise McpEnvKitError(f"Unsupported Windows env target: {target}")


def get_windows_env_var(name: str, target: str) -> str | None:
    winreg = _winreg_module()
    hive, subkey = windows_env_registry_path(target)
    try:
        with winreg.OpenKey(hive, subkey, 0, winreg.KEY_READ) as key:
            value, _ = winreg.QueryValueEx(key, name)
            return str(value)
    except FileNotFoundError:
        return None
    except OSError:
        return None


def set_windows_env_var(name: str, value: str, target: str) -> None:
    winreg = _winreg_module()
    hive, subkey = windows_env_registry_path(target)
    access = winreg.KEY_SET_VALUE
    with winreg.OpenKey(hive, subkey, 0, access) as key:
        winreg.SetValueEx(key, name, 0, winreg.REG_EXPAND_SZ, value)
    broadcast_windows_env_change()


def remove_windows_env_var(name: str, target: str) -> None:
    winreg = _winreg_module()
    hive, subkey = windows_env_registry_path(target)
    try:
        with winreg.OpenKey(hive, subkey, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, name)
    except FileNotFoundError:
        pass
    except OSError:
        pass
    broadcast_windows_env_change()


def broadcast_windows_env_change() -> None:
    if not is_windows():
        return
    try:
        import ctypes

        HWND_BROADCAST = 0xFFFF
        WM_SETTINGCHANGE = 0x001A
        SMTO_ABORTIFHUNG = 0x0002
        result = ctypes.c_ulong()
        ctypes.windll.user32.SendMessageTimeoutW(
            HWND_BROADCAST,
            WM_SETTINGCHANGE,
            0,
            "Environment",
            SMTO_ABORTIFHUNG,
            5000,
            ctypes.byref(result),
        )
    except Exception:
        # Best effort. Apps commonly still need restart.
        pass


def set_environment_variable(name: str, value: str, target: str = "user", env_file: Path | None = None) -> dict[str, Any]:
    validate_env_name(name)
    target_norm = target.lower()
    if target_norm == "process":
        os.environ[name] = value
    elif is_windows():
        if target_norm not in {"user", "machine"}:
            raise McpEnvKitError("Target must be process, user, or machine.")
        set_windows_env_var(name, value, target_norm)
        os.environ[name] = value
    else:
        if target_norm == "machine":
            raise McpEnvKitError("Machine-scope persistent env vars are Windows-only in this Python port.")
        if target_norm == "user":
            write_user_env_nonwindows({name: value}, env_file=env_file)
        os.environ[name] = value
    return {"name": name, "target": target_norm.capitalize(), "available_in_current_process": True, "value_shown": False}


def remove_environment_variable(name: str, target: str = "user", env_file: Path | None = None) -> dict[str, Any]:
    validate_env_name(name)
    target_norm = target.lower()
    if target_norm == "process":
        os.environ.pop(name, None)
    elif is_windows():
        if target_norm not in {"user", "machine"}:
            raise McpEnvKitError("Target must be process, user, or machine.")
        remove_windows_env_var(name, target_norm)
        os.environ.pop(name, None)
    else:
        if target_norm == "machine":
            raise McpEnvKitError("Machine-scope persistent env vars are Windows-only in this Python port.")
        if target_norm == "user":
            remove_user_env_nonwindows([name], env_file=env_file)
        os.environ.pop(name, None)
    return {"name": name, "target": target_norm.capitalize(), "removed": True}


def get_environment_variable_status(names: Sequence[str], env_file: Path | None = None) -> list[EnvStatus]:
    user_values_nonwindows = read_user_env_nonwindows(env_file) if not is_windows() else {}
    statuses: list[EnvStatus] = []
    for name in names:
        validate_env_name(name)
        process_value = os.environ.get(name)
        if is_windows():
            user_value = get_windows_env_var(name, "user")
            machine_value = get_windows_env_var(name, "machine")
        else:
            user_value = user_values_nonwindows.get(name)
            machine_value = None
        statuses.append(
            EnvStatus(
                name=name,
                in_process=bool(process_value),
                in_user=bool(user_value),
                in_machine=bool(machine_value),
            )
        )
    return statuses


def harden_file(path: Path) -> None:
    try:
        path.chmod(stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        pass
    if is_windows():
        try:
            username = os.environ.get("USERNAME") or getpass.getuser()
            subprocess.run(["icacls.exe", str(path), "/inheritance:r"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            subprocess.run(["icacls.exe", str(path), "/grant:r", f"{username}:F"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            subprocess.run(
                ["icacls.exe", str(path), "/remove:g", "Users", "Authenticated Users", "Everyone"],
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except Exception:
            pass


def default_wrapper_directory() -> Path:
    if is_windows():
        base = Path(os.environ.get("USERPROFILE") or str(Path.home()))
        return base / ".mcp-envkit" / "wrappers"
    return Path.home() / ".mcp-envkit" / "wrappers"


def powershell_wrapper_content(
    *,
    name: str,
    command: str,
    args: Sequence[str],
    env_vars: Sequence[str],
    static_env: Mapping[str, str],
) -> str:
    env_array = "@(" + ", ".join(ps_single_quoted(v) for v in env_vars) + ")"
    arg_array = "@(" + ", ".join(ps_single_quoted(v) for v in args) + ")"
    if static_env:
        lines = [f"    {ps_single_quoted(k)} = {ps_single_quoted(v)}" for k, v in static_env.items()]
        static_block = "@{\n" + "\n".join(lines) + "\n}"
    else:
        static_block = "@{}"
    return f"""# Generated by McpEnvKit Python.
# Purpose: launch MCP server {ps_single_quoted(name)} without storing secrets in client config JSON.
$ErrorActionPreference = 'Stop'

$requiredEnvVars = {env_array}

foreach ($envName in $requiredEnvVars) {{
    $value = [Environment]::GetEnvironmentVariable($envName, 'Process')

    if ([string]::IsNullOrEmpty($value)) {{
        $value = [Environment]::GetEnvironmentVariable($envName, 'User')
    }}

    if ([string]::IsNullOrEmpty($value)) {{
        $value = [Environment]::GetEnvironmentVariable($envName, 'Machine')
    }}

    if ([string]::IsNullOrEmpty($value)) {{
        throw "Missing required environment variable '$envName' in Process, User, or Machine scope."
    }}

    Set-Item -Path "Env:$envName" -Value $value
}}

$staticEnv = {static_block}

foreach ($key in $staticEnv.Keys) {{
    Set-Item -Path "Env:$key" -Value $staticEnv[$key]
}}

$mcpCommand = {ps_single_quoted(command)}
$mcpArgs = {arg_array}

& $mcpCommand @mcpArgs

if ($null -ne $global:LASTEXITCODE) {{
    exit $global:LASTEXITCODE
}}

exit 0
"""


def sh_wrapper_content(
    *,
    name: str,
    command: str,
    args: Sequence[str],
    env_vars: Sequence[str],
    static_env: Mapping[str, str],
) -> str:
    checks = "\n".join(
        f"if [ -z \"${{{v}:-}}\" ]; then echo 'Missing required environment variable {v}' >&2; exit 1; fi"
        for v in env_vars
    )
    exports = "\n".join(f"export {k}={shlex.quote(v)}" for k, v in static_env.items())
    quoted_cmd = shlex.quote(command)
    quoted_args = " ".join(shlex.quote(a) for a in args)
    exec_line = f"exec {quoted_cmd} {quoted_args}".rstrip()
    return f"""#!/usr/bin/env sh
# Generated by McpEnvKit Python.
# Purpose: launch MCP server {shlex.quote(name)} without storing secrets in client config JSON.
set -eu

MCP_ENVKIT_ENV_FILE="${{MCP_ENVKIT_ENV_FILE:-$HOME/.mcp-envkit/env}}"
if [ -f "$MCP_ENVKIT_ENV_FILE" ]; then
  # shellcheck disable=SC1090
  . "$MCP_ENVKIT_ENV_FILE"
fi

{checks}

{exports}

{exec_line}
"""


def new_mcp_server_wrapper(
    *,
    name: str,
    command: str,
    args: Sequence[str] | None = None,
    env_vars: Sequence[str] | None = None,
    static_env: Mapping[str, str] | None = None,
    output_directory: Path | None = None,
    shell: str = "auto",
    force: bool = False,
) -> WrapperResult:
    validate_server_name(name)
    args = list(args or [])
    env_vars = list(env_vars or [])
    static_env = dict(static_env or {})
    for env_name in env_vars:
        validate_env_name(env_name)
    for key in static_env:
        validate_env_name(str(key))

    actual_shell = shell.lower()
    if actual_shell == "auto":
        actual_shell = "powershell" if is_windows() else "sh"
    if actual_shell not in {"powershell", "sh"}:
        raise McpEnvKitError("Wrapper shell must be auto, powershell, or sh.")

    out_dir = (output_directory or default_wrapper_directory()).expanduser().resolve()
    ext = ".mcp.ps1" if actual_shell == "powershell" else ".mcp.sh"
    wrapper_path = out_dir / f"{name}{ext}"
    if wrapper_path.exists() and not force:
        raise McpEnvKitError(f"Wrapper already exists: {wrapper_path}. Use --force to overwrite.")

    content = (
        powershell_wrapper_content(name=name, command=command, args=args, env_vars=env_vars, static_env=static_env)
        if actual_shell == "powershell"
        else sh_wrapper_content(name=name, command=command, args=args, env_vars=env_vars, static_env=static_env)
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    wrapper_path.write_text(content, encoding="utf-8")
    harden_file(wrapper_path)
    if actual_shell == "sh":
        try:
            wrapper_path.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
        except OSError:
            pass

    return WrapperResult(
        name=name,
        path=str(wrapper_path),
        command=command,
        args=args,
        env_vars=env_vars,
        shell=actual_shell,
    )


def new_codex_mcp_stanza(
    *,
    name: str,
    command: str | None = None,
    args: Sequence[str] | None = None,
    url: str | None = None,
    bearer_token_env_var: str | None = None,
    env_vars: Sequence[str] | None = None,
    static_env: Mapping[str, str] | None = None,
    enabled: bool = True,
    startup_timeout_sec: int = DEFAULT_STARTUP_TIMEOUT_SEC,
    cwd: str | None = None,
) -> str:
    validate_server_name(name)
    args = list(args or [])
    env_vars = list(env_vars or [])
    static_env = dict(static_env or {})
    for env_name in env_vars:
        validate_env_name(env_name)
    for key in static_env:
        validate_env_name(str(key))
    if bearer_token_env_var:
        validate_env_name(bearer_token_env_var)
    if bool(command) == bool(url):
        raise McpEnvKitError("Specify exactly one of command or url.")

    server_key = toml_bare_or_quoted_key(name)
    lines = [f"[mcp_servers.{server_key}]"]
    if url:
        lines.append(f"url = {toml_string(url)}")
        if bearer_token_env_var:
            lines.append(f"bearer_token_env_var = {toml_string(bearer_token_env_var)}")
    else:
        assert command is not None
        lines.append(f"command = {toml_string(command)}")
        lines.append("args = [" + ", ".join(toml_string(a) for a in args) + "]")
        if cwd:
            lines.append(f"cwd = {toml_string(cwd)}")
        if env_vars:
            lines.append("env_vars = [" + ", ".join(toml_string(v) for v in env_vars) + "]")
    lines.append(f"enabled = {str(enabled).lower()}")
    if startup_timeout_sec > 0:
        lines.append(f"startup_timeout_sec = {startup_timeout_sec}")
    if static_env:
        env_pairs = [f"{toml_bare_or_quoted_key(k)} = {toml_string(str(v))}" for k, v in static_env.items()]
        lines.append("env = { " + ", ".join(env_pairs) + " }")
    return os.linesep.join(lines)


def new_cline_mcp_stanza(
    *,
    name: str,
    wrapper_path: str | None = None,
    command: str | None = None,
    args: Sequence[str] | None = None,
    env: Mapping[str, str] | None = None,
    disabled: bool = False,
    timeout: int = DEFAULT_STARTUP_TIMEOUT_SEC,
    auto_approve: Sequence[str] | None = None,
    wrapper_shell: str = "auto",
) -> str:
    validate_server_name(name)
    args = list(args or [])
    env = dict(env or {})
    auto_approve = list(auto_approve or [])
    if bool(wrapper_path) == bool(command):
        raise McpEnvKitError("Specify exactly one of wrapper_path or command.")

    if wrapper_path:
        if wrapper_shell == "auto":
            wrapper_shell = "powershell" if str(wrapper_path).lower().endswith(".ps1") or is_windows() else "sh"
        if wrapper_shell == "powershell":
            server: dict[str, Any] = {
                "command": "powershell.exe",
                "args": ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(Path(wrapper_path).expanduser())],
                "disabled": disabled,
                "timeout": timeout,
                "autoApprove": auto_approve,
            }
        elif wrapper_shell == "sh":
            server = {
                "command": "sh",
                "args": [str(Path(wrapper_path).expanduser())],
                "disabled": disabled,
                "timeout": timeout,
                "autoApprove": auto_approve,
            }
        else:
            raise McpEnvKitError("wrapper_shell must be auto, powershell, or sh.")
    else:
        assert command is not None
        server = {"command": command, "args": args, "disabled": disabled, "timeout": timeout, "autoApprove": auto_approve}
        if env:
            server["env"] = env
    return json_pretty({"mcpServers": {name: server}})


def new_mcp_client_stanzas(
    *,
    name: str,
    command: str,
    args: Sequence[str] | None = None,
    env_vars: Sequence[str] | None = None,
    static_env: Mapping[str, str] | None = None,
    enabled: bool = True,
    startup_timeout_sec: int = DEFAULT_STARTUP_TIMEOUT_SEC,
    wrapper_directory: Path | None = None,
    wrapper_shell: str = "auto",
    force: bool = False,
) -> ClientStanzasResult:
    wrapper = new_mcp_server_wrapper(
        name=name,
        command=command,
        args=args or [],
        env_vars=env_vars or [],
        static_env=static_env or {},
        output_directory=wrapper_directory,
        shell=wrapper_shell,
        force=force,
    )
    codex = new_codex_mcp_stanza(
        name=name,
        command=command,
        args=args or [],
        env_vars=env_vars or [],
        static_env=static_env or {},
        enabled=enabled,
        startup_timeout_sec=startup_timeout_sec,
    )
    cline = new_cline_mcp_stanza(
        name=name,
        wrapper_path=wrapper.path,
        disabled=not enabled,
        timeout=startup_timeout_sec,
        wrapper_shell=wrapper.shell,
    )
    return ClientStanzasResult(name=name, wrapper_path=wrapper.path, codex_toml=codex, cline_json=cline)


def add_common_server_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--name", required=True, help="MCP server name")
    parser.add_argument("--command", required=True, help="Command used to launch the stdio MCP server")
    parser.add_argument("--arg", dest="args", action="append", default=[], help="Command argument. Can be repeated.")
    parser.add_argument("--env-var", dest="env_vars", action="append", default=[], help="Required env var name. Can be repeated.")
    parser.add_argument("--static-env", action="append", default=[], metavar="KEY=VALUE", help="Static non-secret env var. Can be repeated.")
    parser.add_argument("--startup-timeout-sec", type=int, default=DEFAULT_STARTUP_TIMEOUT_SEC)
    parser.add_argument("--disabled", action="store_true", help="Generate disabled Cline config / disabled Codex config")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Secret-safe MCP config helpers for Codex and Cline.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"mcp_envkit.py {VERSION}")
    sub = parser.add_subparsers(dest="command_name", required=True)

    p_set = sub.add_parser("set-env", help="Set an environment variable without echoing its value")
    p_set.add_argument("name")
    value_group = p_set.add_mutually_exclusive_group()
    value_group.add_argument("--value")
    value_group.add_argument("--secret", action="store_true", help="Prompt securely for the value")
    p_set.add_argument("--target", choices=["process", "user", "machine"], default="user")
    p_set.add_argument("--env-file", type=Path, help="Non-Windows persistent env file")

    p_remove = sub.add_parser("remove-env", help="Remove an environment variable")
    p_remove.add_argument("name")
    p_remove.add_argument("--target", choices=["process", "user", "machine"], default="user")
    p_remove.add_argument("--env-file", type=Path, help="Non-Windows persistent env file")

    p_status = sub.add_parser("status", help="Check whether env vars exist without printing values")
    p_status.add_argument("names", nargs="+")
    p_status.add_argument("--env-file", type=Path, help="Non-Windows persistent env file")

    p_wrapper = sub.add_parser("wrapper", help="Create an MCP server wrapper script")
    add_common_server_args(p_wrapper)
    p_wrapper.add_argument("--output-directory", type=Path, default=default_wrapper_directory())
    p_wrapper.add_argument("--wrapper-shell", choices=["auto", "powershell", "sh"], default="auto")
    p_wrapper.add_argument("--force", action="store_true")

    p_codex = sub.add_parser("codex-stanza", help="Print a Codex config.toml MCP stanza")
    codex_mode = p_codex.add_mutually_exclusive_group(required=True)
    codex_mode.add_argument("--command", help="Command used to launch a stdio MCP server")
    codex_mode.add_argument("--url", help="URL for an HTTP MCP server")
    p_codex.add_argument("--name", required=True)
    p_codex.add_argument("--arg", dest="args", action="append", default=[])
    p_codex.add_argument("--env-var", dest="env_vars", action="append", default=[])
    p_codex.add_argument("--static-env", action="append", default=[], metavar="KEY=VALUE")
    p_codex.add_argument("--bearer-token-env-var")
    p_codex.add_argument("--cwd")
    p_codex.add_argument("--startup-timeout-sec", type=int, default=DEFAULT_STARTUP_TIMEOUT_SEC)
    p_codex.add_argument("--disabled", action="store_true")

    p_cline = sub.add_parser("cline-stanza", help="Print a Cline MCP JSON stanza")
    cline_mode = p_cline.add_mutually_exclusive_group(required=True)
    cline_mode.add_argument("--wrapper-path")
    cline_mode.add_argument("--command")
    p_cline.add_argument("--name", required=True)
    p_cline.add_argument("--arg", dest="args", action="append", default=[])
    p_cline.add_argument("--env", action="append", default=[], metavar="KEY=VALUE", help="Direct Cline env value; avoid for secrets")
    p_cline.add_argument("--disabled", action="store_true")
    p_cline.add_argument("--timeout", type=int, default=DEFAULT_STARTUP_TIMEOUT_SEC)
    p_cline.add_argument("--auto-approve", action="append", default=[])
    p_cline.add_argument("--wrapper-shell", choices=["auto", "powershell", "sh"], default="auto")

    p_stanzas = sub.add_parser("stanzas", help="Create wrapper and print both Codex TOML and Cline JSON")
    add_common_server_args(p_stanzas)
    p_stanzas.add_argument("--wrapper-directory", type=Path, default=default_wrapper_directory())
    p_stanzas.add_argument("--wrapper-shell", choices=["auto", "powershell", "sh"], default="auto")
    p_stanzas.add_argument("--force", action="store_true")
    p_stanzas.add_argument("--json", action="store_true", help="Print one JSON object instead of human-readable sections")

    p_self = sub.add_parser("self-test", help="Run built-in smoke tests")
    p_self.add_argument("--keep-temp", action="store_true")
    return parser


def handle_args(args: argparse.Namespace) -> int:
    if args.command_name == "set-env":
        validate_env_name(args.name)
        if args.value is not None:
            value = args.value
        elif args.secret:
            value = getpass.getpass(f"Enter value for {args.name}: ")
        else:
            value = input(f"Enter value for {args.name}: ")
        print(json_pretty(set_environment_variable(args.name, value, target=args.target, env_file=args.env_file)))
        return 0

    if args.command_name == "remove-env":
        print(json_pretty(remove_environment_variable(args.name, target=args.target, env_file=args.env_file)))
        return 0

    if args.command_name == "status":
        statuses = [asdict(s) for s in get_environment_variable_status(args.names, env_file=args.env_file)]
        print(json_pretty(statuses))
        return 0

    if args.command_name == "wrapper":
        static_env = parse_key_value(args.static_env, "--static-env")
        result = new_mcp_server_wrapper(
            name=args.name,
            command=args.command,
            args=args.args,
            env_vars=args.env_vars,
            static_env=static_env,
            output_directory=args.output_directory,
            shell=args.wrapper_shell,
            force=args.force,
        )
        print(json_pretty(asdict(result)))
        return 0

    if args.command_name == "codex-stanza":
        static_env = parse_key_value(args.static_env, "--static-env")
        print(
            new_codex_mcp_stanza(
                name=args.name,
                command=args.command,
                args=args.args,
                url=args.url,
                bearer_token_env_var=args.bearer_token_env_var,
                env_vars=args.env_vars,
                static_env=static_env,
                enabled=not args.disabled,
                startup_timeout_sec=args.startup_timeout_sec,
                cwd=args.cwd,
            )
        )
        return 0

    if args.command_name == "cline-stanza":
        direct_env = parse_key_value(args.env, "--env")
        print(
            new_cline_mcp_stanza(
                name=args.name,
                wrapper_path=args.wrapper_path,
                command=args.command,
                args=args.args,
                env=direct_env,
                disabled=args.disabled,
                timeout=args.timeout,
                auto_approve=args.auto_approve,
                wrapper_shell=args.wrapper_shell,
            )
        )
        return 0

    if args.command_name == "stanzas":
        static_env = parse_key_value(args.static_env, "--static-env")
        result = new_mcp_client_stanzas(
            name=args.name,
            command=args.command,
            args=args.args,
            env_vars=args.env_vars,
            static_env=static_env,
            enabled=not args.disabled,
            startup_timeout_sec=args.startup_timeout_sec,
            wrapper_directory=args.wrapper_directory,
            wrapper_shell=args.wrapper_shell,
            force=args.force,
        )
        if args.json:
            print(json_pretty(asdict(result)))
        else:
            print(f"Wrapper: {result.wrapper_path}")
            print("\n## Codex config.toml stanza\n")
            print(result.codex_toml)
            print("\n## Cline MCP JSON stanza\n")
            print(result.cline_json)
        return 0

    if args.command_name == "self-test":
        run_self_test(keep_temp=args.keep_temp)
        print("Self-test passed")
        return 0

    raise McpEnvKitError(f"Unknown command: {args.command_name}")


def run_self_test(keep_temp: bool = False) -> None:
    validate_env_name("HOMEASSISTANT_TOKEN")
    try:
        validate_env_name("1BAD")
    except McpEnvKitError:
        pass
    else:
        raise AssertionError("invalid env name was accepted")

    codex = new_codex_mcp_stanza(
        name="homeassistant",
        command="uvx",
        args=["ha-mcp@latest"],
        env_vars=["HOMEASSISTANT_TOKEN", "HOMEASSISTANT_URL"],
    )
    assert "[mcp_servers.homeassistant]" in codex
    assert 'env_vars = ["HOMEASSISTANT_TOKEN", "HOMEASSISTANT_URL"]' in codex

    cline = new_cline_mcp_stanza(name="homeassistant", wrapper_path="C:/Users/test/.mcp-envkit/wrappers/homeassistant.mcp.ps1", wrapper_shell="powershell")
    assert '"powershell.exe"' in cline
    assert '"homeassistant"' in cline

    tmp_obj = tempfile.TemporaryDirectory()
    tmp = Path(tmp_obj.name)
    try:
        wrapper = new_mcp_server_wrapper(
            name="morph-mcp",
            command="npx",
            args=["--prefer-offline", "-y", "@morphllm/morphmcp@0.8.183"],
            env_vars=["MORPH_API_KEY"],
            static_env={"DISABLED_TOOLS": ""},
            output_directory=tmp,
            shell="powershell",
            force=True,
        )
        assert Path(wrapper.path).exists()
        content = Path(wrapper.path).read_text(encoding="utf-8")
        assert "MORPH_API_KEY" in content
        assert "@morphllm/morphmcp@0.8.183" in content

        result = new_mcp_client_stanzas(
            name="homeassistant",
            command="uvx",
            args=["ha-mcp@latest"],
            env_vars=["HOMEASSISTANT_TOKEN", "HOMEASSISTANT_URL"],
            wrapper_directory=tmp,
            wrapper_shell="powershell",
            force=True,
        )
        assert "Codex" not in result.codex_toml
        assert "mcpServers" in result.cline_json
    finally:
        if keep_temp:
            print(f"Temp kept: {tmp}")
        else:
            tmp_obj.cleanup()


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return handle_args(args)
    except McpEnvKitError as exc:
        print(f"mcp_envkit.py: error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
