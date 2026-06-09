from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


EXCLUDED_DIRECTORY_NAMES = {
    ".agent-portability",
    ".git",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".venv",
    "__pycache__",
    "build",
    "dist",
    "portable-output",
    "venv",
}
EXCLUDED_FILE_NAMES = {".coverage"}
EXCLUDED_FILE_SUFFIXES = {".pyc", ".pyo", ".tar", ".tgz", ".whl", ".zip"}


def is_excluded(path: Path, relative_path: Path, output_path: Path) -> bool:
    if path.resolve() == output_path.resolve():
        return True
    if path.is_symlink():
        return True
    if any(
        part in EXCLUDED_DIRECTORY_NAMES or part.endswith(".egg-info")
        for part in relative_path.parts[:-1]
    ):
        return True
    if path.name in EXCLUDED_FILE_NAMES:
        return True
    if path.name.endswith(".tar.gz"):
        return True
    return path.suffix.lower() in EXCLUDED_FILE_SUFFIXES


def build_manifest(root: Path, output_path: Path) -> dict[str, list[dict[str, object]]]:
    files: list[dict[str, object]] = []
    candidates = sorted(
        (path for path in root.rglob("*") if path.is_file()),
        key=lambda path: path.relative_to(root).as_posix(),
    )
    for path in candidates:
        relative_path = path.relative_to(root)
        if is_excluded(path, relative_path, output_path):
            continue
        data = path.read_bytes()
        files.append(
            {
                "path": relative_path.as_posix(),
                "sha256": hashlib.sha256(data).hexdigest(),
                "size": len(data),
            }
        )
    return {"files": files}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build a deterministic repository integrity manifest."
    )
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--output", type=Path, default=Path("release-integrity.json"))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = args.root.resolve()
    output_path = args.output
    if not output_path.is_absolute():
        output_path = root / output_path
    output_path.parent.mkdir(parents=True, exist_ok=True)
    manifest = build_manifest(root, output_path)
    output_path.write_bytes(
        (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8")
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
