from __future__ import annotations

import os
import platform
from pathlib import Path


def user_codex_config_dir() -> Path:
    return Path.home() / ".codex"


def user_cline_config_dir() -> Path:
    system = platform.system().lower()
    if system == "windows":
        return Path(os.environ.get("APPDATA", str(Path.home() / "AppData" / "Roaming"))) / "Code" / "User" / "globalStorage" / "saoudrizwan.claude-dev" / "settings"
    return Path.home() / ".cline"


def user_env_file() -> Path:
    return Path.home() / ".mcp-envkit" / "env"
