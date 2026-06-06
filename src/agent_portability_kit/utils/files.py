from __future__ import annotations

import fnmatch
import hashlib
from pathlib import Path
from typing import Iterable, Sequence

DEFAULT_EXCLUDE_GLOBS = (
    ".git/**",
    ".hg/**",
    ".svn/**",
    "node_modules/**",
    ".venv/**",
    "venv/**",
    "__pycache__/**",
    ".pytest_cache/**",
    ".mypy_cache/**",
    ".ruff_cache/**",
    ".cache/**",
    ".codex/.tmp/**",
    ".codex/plugins/**",
    "Downloads/**",
    "AppData/**",
    "Library/Caches/**",
)

TEXT_EXTENSIONS = {".md", ".json", ".toml", ".yaml", ".yml", ".txt"}


def rel_posix(path: Path, root: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def matches_glob(rel: str, pattern: str) -> bool:
    rel = rel.replace("\\", "/").lstrip("./")
    pattern = pattern.replace("\\", "/").lstrip("./")
    return (
        fnmatch.fnmatch(rel, pattern)
        or fnmatch.fnmatch("/" + rel, pattern)
        or fnmatch.fnmatch(rel, f"**/{pattern}")
    )


def is_excluded(rel: str, patterns: Sequence[str]) -> bool:
    return any(matches_glob(rel, pattern) for pattern in patterns)


def iter_text_files(root: Path, excludes: Sequence[str] = DEFAULT_EXCLUDE_GLOBS) -> Iterable[Path]:
    root = root.resolve()
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        rel = rel_posix(path, root)
        if is_excluded(rel, excludes):
            continue
        if path.name in {"SKILL.md", "AGENTS.md", "CLAUDE.md", "GEMINI.md"} or path.suffix.lower() in TEXT_EXTENSIONS:
            yield path


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_text(path: Path, max_bytes: int = 5 * 1024 * 1024) -> str:
    raw = path.read_bytes()
    if len(raw) > max_bytes:
        raw = raw[:max_bytes]
    return raw.decode("utf-8", errors="replace")
