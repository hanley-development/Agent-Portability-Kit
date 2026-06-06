from __future__ import annotations

import hashlib
import io
import json
import tarfile
import zipfile
from pathlib import Path
from typing import Mapping

PACKAGE_SCHEMA = "agent-portability-kit/package/v1"
ZIP_TIMESTAMP = (1980, 1, 1, 0, 0, 0)


def package_manifest(
    files: Mapping[str, bytes],
    *,
    package_format: str,
) -> dict[str, object]:
    return {
        "schema": PACKAGE_SCHEMA,
        "format": package_format,
        "files": [
            {
                "path": normalize_package_path(path),
                "size": len(content),
                "sha256": hashlib.sha256(content).hexdigest(),
            }
            for path, content in sorted(files.items())
        ],
    }


def build_deterministic_zip(files: Mapping[str, bytes], output: Path) -> None:
    normalized = _normalized_files(files)
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(
        output,
        "w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=9,
    ) as stream:
        for path, content in normalized:
            info = zipfile.ZipInfo(path, ZIP_TIMESTAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            stream.writestr(info, content)


def build_deterministic_tar(files: Mapping[str, bytes], output: Path) -> None:
    normalized = _normalized_files(files)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(output, "w", format=tarfile.PAX_FORMAT) as stream:
        for path, content in normalized:
            info = tarfile.TarInfo(path)
            info.size = len(content)
            info.mtime = 0
            info.mode = 0o644
            info.uid = 0
            info.gid = 0
            info.uname = ""
            info.gname = ""
            stream.addfile(info, io.BytesIO(content))


def manifest_bytes(files: Mapping[str, bytes], *, package_format: str) -> bytes:
    return (
        json.dumps(
            package_manifest(files, package_format=package_format),
            indent=2,
            sort_keys=True,
        )
        + "\n"
    ).encode("utf-8")


def normalize_package_path(path: str) -> str:
    normalized = path.replace("\\", "/").lstrip("./")
    if not normalized or normalized.startswith("/") or ".." in normalized.split("/"):
        raise ValueError(f"unsafe package path: {path}")
    return normalized


def _normalized_files(files: Mapping[str, bytes]) -> list[tuple[str, bytes]]:
    result: list[tuple[str, bytes]] = []
    seen: set[str] = set()
    for raw_path, content in files.items():
        path = normalize_package_path(raw_path)
        folded = path.casefold()
        if folded in seen:
            raise ValueError(f"duplicate package path: {path}")
        seen.add(folded)
        result.append((path, bytes(content)))
    return sorted(result)
