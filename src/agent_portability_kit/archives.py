from __future__ import annotations

import shutil
import stat
import tarfile
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath


class ArchiveSafetyError(ValueError):
    pass


@dataclass(frozen=True)
class ArchiveLimits:
    max_members: int = 10_000
    max_expanded_bytes: int = 512 * 1024 * 1024
    max_member_bytes: int = 64 * 1024 * 1024
    max_compression_ratio: int = 200


def safe_extract_archive(
    archive: Path,
    destination: Path,
    *,
    limits: ArchiveLimits = ArchiveLimits(),
) -> list[str]:
    suffixes = "".join(archive.suffixes).lower()
    if suffixes.endswith(".zip"):
        entries = _inspect_zip(archive, limits)
        destination.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(archive) as stream:
            for name, member in entries:
                target = destination / name
                target.parent.mkdir(parents=True, exist_ok=True)
                with stream.open(member) as source, target.open("wb") as output:
                    shutil.copyfileobj(source, output)
        return [name for name, _ in entries]
    if suffixes.endswith(".tar") or suffixes.endswith(".tar.gz") or suffixes.endswith(".tgz"):
        entries = _inspect_tar(archive, limits)
        destination.mkdir(parents=True, exist_ok=True)
        with tarfile.open(archive, "r:*") as stream:
            for name, member in entries:
                source = stream.extractfile(member)
                if source is None:
                    raise ArchiveSafetyError(f"unable to read archive member: {name}")
                target = destination / name
                target.parent.mkdir(parents=True, exist_ok=True)
                with source, target.open("wb") as output:
                    shutil.copyfileobj(source, output)
        return [name for name, _ in entries]
    raise ArchiveSafetyError(f"unsupported archive format: {archive.name}")


def _inspect_zip(
    archive: Path,
    limits: ArchiveLimits,
) -> list[tuple[str, zipfile.ZipInfo]]:
    with zipfile.ZipFile(archive) as stream:
        members = [member for member in stream.infolist() if not member.is_dir()]
        _check_member_count(len(members), limits)
        entries: list[tuple[str, zipfile.ZipInfo]] = []
        total = 0
        seen: set[str] = set()
        for member in members:
            name = _safe_member_name(member.filename, seen)
            mode = member.external_attr >> 16
            if stat.S_ISLNK(mode):
                raise ArchiveSafetyError(f"archive links are not allowed: {name}")
            _check_size(member.file_size, name, limits)
            if member.compress_size == 0:
                ratio = member.file_size if member.file_size else 1
            else:
                ratio = member.file_size / member.compress_size
            if ratio > limits.max_compression_ratio:
                raise ArchiveSafetyError(f"suspicious compression ratio: {name}")
            total += member.file_size
            entries.append((name, member))
        _check_total(total, limits)
        return entries


def _inspect_tar(
    archive: Path,
    limits: ArchiveLimits,
) -> list[tuple[str, tarfile.TarInfo]]:
    with tarfile.open(archive, "r:*") as stream:
        members = [member for member in stream.getmembers() if not member.isdir()]
        _check_member_count(len(members), limits)
        entries: list[tuple[str, tarfile.TarInfo]] = []
        total = 0
        seen: set[str] = set()
        for member in members:
            name = _safe_member_name(member.name, seen)
            if not member.isfile():
                raise ArchiveSafetyError(f"archive links or special files are not allowed: {name}")
            _check_size(member.size, name, limits)
            total += member.size
            entries.append((name, member))
        _check_total(total, limits)
        return entries


def _safe_member_name(raw: str, seen: set[str]) -> str:
    normalized = raw.replace("\\", "/")
    path = PurePosixPath(normalized)
    if (
        not normalized
        or normalized.startswith("/")
        or normalized.startswith("//")
        or (len(normalized) >= 2 and normalized[1] == ":")
        or any(part in {"", ".", ".."} for part in path.parts)
    ):
        raise ArchiveSafetyError(f"unsafe path in archive: {raw}")
    name = path.as_posix()
    folded = name.casefold()
    if folded in seen:
        raise ArchiveSafetyError(f"duplicate archive destination: {name}")
    seen.add(folded)
    return name


def _check_member_count(count: int, limits: ArchiveLimits) -> None:
    if count > limits.max_members:
        raise ArchiveSafetyError("archive member limit exceeded")


def _check_size(size: int, name: str, limits: ArchiveLimits) -> None:
    if size < 0 or size > limits.max_member_bytes:
        raise ArchiveSafetyError(f"archive member size limit exceeded: {name}")


def _check_total(total: int, limits: ArchiveLimits) -> None:
    if total > limits.max_expanded_bytes:
        raise ArchiveSafetyError("archive expanded size limit exceeded")
