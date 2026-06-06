from __future__ import annotations

import hashlib
import json
import re
from typing import Any

SUPPORTED_SCHEMA_MAJOR = 1
SCHEMA_VERSION_RE = re.compile(
    r"^agent-portability-kit/[a-z0-9-]+/v(?P<major>\d+)\.(?P<minor>\d+)$"
)


class SchemaVersionError(ValueError):
    pass


def canonical_json(value: Any) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        indent=2,
        sort_keys=True,
        separators=(",", ": "),
    ) + "\n"


def content_sha256(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def parse_schema_version(value: str) -> tuple[int, int]:
    match = SCHEMA_VERSION_RE.fullmatch(value)
    if not match:
        raise SchemaVersionError(f"invalid schema version: {value}")
    major = int(match.group("major"))
    minor = int(match.group("minor"))
    if major != SUPPORTED_SCHEMA_MAJOR:
        raise SchemaVersionError(
            f"unsupported schema major {major}; expected {SUPPORTED_SCHEMA_MAJOR}"
        )
    return major, minor
