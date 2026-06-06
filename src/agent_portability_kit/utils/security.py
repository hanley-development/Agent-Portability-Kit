from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

from ..models import SecretFinding

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private-key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----", re.I)),
    ("github-token", re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b")),
    ("github-pat", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("openai-style-token", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("slack-token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("secret-assignment", re.compile(r"(?i)\b(api[_-]?key|token|password|passwd|secret|client[_-]?secret|access[_-]?key)\b\s*[:=]\s*['\"]?[^\s'\"]{8,}")),
    ("authorization-header", re.compile(r"(?i)\bauthorization\s*:\s*bearer\s+[^\s]+")),
    ("bearer-token", re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{16,}")),
)

SECRET_MARKERS = {
    "api_key", "apikey", "token", "password", "passwd", "secret", "private_key",
    "access_key", "client_secret", "authorization", "bearer",
}

PRIVATE_NAME_PATTERNS = (
    re.compile(r"(^|[\\/])\.env", re.I),
    re.compile(r"(^|[\\/])secrets?([.\\/-]|$)", re.I),
    re.compile(r"(^|[\\/])private([.\\/-]|$)", re.I),
    re.compile(r"(^|[\\/])credentials?([.\\/-]|$)", re.I),
    re.compile(r"(^|[\\/])local[-_.]", re.I),
    re.compile(r"\.local\.md$", re.I),
)


def scan_text_for_secrets(text: str, path: str) -> list[SecretFinding]:
    findings: list[SecretFinding] = []
    for line_no, line in enumerate(text.splitlines(), 1):
        low = line.lower()
        for marker in SECRET_MARKERS:
            # Marker-only findings must look like the marker itself is a key/assignment,
            # not prose such as "Secret values are intentionally not included."
            marker_rx = re.compile(rf"(?i)(?:^|[\\s'\"{{,]){re.escape(marker)}(?:[\\s'\"])*[:=]")
            if marker_rx.search(line):
                findings.append(SecretFinding(path=path, marker=marker, line=line_no, redacted_preview=redact(line)))
                break
        for name, pat in SECRET_PATTERNS:
            if pat.search(line):
                findings.append(SecretFinding(path=path, marker=name, line=line_no, redacted_preview=redact(line)))
                break
    return dedupe_findings(findings)


def dedupe_findings(findings: Iterable[SecretFinding]) -> list[SecretFinding]:
    seen: set[tuple[str, str, int | None]] = set()
    out: list[SecretFinding] = []
    for f in findings:
        key = (f.path, f.marker, f.line)
        if key not in seen:
            out.append(f)
            seen.add(key)
    return out


def redact(line: str) -> str:
    s = line.strip()
    s = re.sub(r"(?i)(api[_-]?key|token|password|passwd|secret|client[_-]?secret|access[_-]?key)(\s*[:=]\s*)[^\s'\"]+", r"\1\2<redacted>", s)
    s = re.sub(r"(?i)(authorization\s*:\s*bearer\s+)[^\s]+", r"\1<redacted>", s)
    if len(s) > 120:
        s = s[:117] + "..."
    return s


def looks_private_path(path: str | Path) -> bool:
    p = str(path).replace("\\", "/")
    return any(rx.search(p) for rx in PRIVATE_NAME_PATTERNS)
