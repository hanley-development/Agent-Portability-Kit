from __future__ import annotations

import re
from hashlib import sha1


def slugify(value: str, fallback: str = "artifact") -> str:
    s = value.strip().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    s = re.sub(r"-+", "-", s).strip("-")
    if not s:
        s = fallback
    if len(s) > 80:
        digest = sha1(s.encode("utf-8")).hexdigest()[:8]
        s = f"{s[:70].strip('-')}-{digest}"
    return s


def unique_name(base: str, used: set[str]) -> str:
    if base not in used:
        used.add(base)
        return base
    n = 2
    while f"{base}-{n}" in used:
        n += 1
    value = f"{base}-{n}"
    used.add(value)
    return value
