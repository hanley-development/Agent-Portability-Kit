from __future__ import annotations

import re
from typing import Any


def split_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    if not text.startswith("---\n") and not text.startswith("---\r\n"):
        return {}, text
    # Preserve CRLF tolerance.
    m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n?(.*)$", text, flags=re.S)
    if not m:
        return {}, text
    raw = m.group(1)
    body = m.group(2)
    return parse_simple_yaml(raw), body


def parse_simple_yaml(raw: str) -> dict[str, Any]:
    """Parse the small YAML subset common in agent skill frontmatter.

    This deliberately avoids a PyYAML dependency for cross-platform portability.
    It supports scalar keys, quoted strings, booleans, simple lists, and nested
    maps used by metadata blocks. Unknown complex shapes are preserved as strings.
    """
    result: dict[str, Any] = {}
    stack: list[tuple[int, dict[str, Any] | list[Any]]] = [(-1, result)]
    last_key_by_indent: dict[int, str] = {}
    lines = raw.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        indent = len(line) - len(line.lstrip(" "))
        stripped = line.strip()
        while stack and indent <= stack[-1][0]:
            stack.pop()
        parent = stack[-1][1]
        if stripped.startswith("- "):
            value = parse_scalar(stripped[2:].strip())
            if isinstance(parent, list):
                parent.append(value)
            i += 1
            continue
        if ":" in stripped:
            key, value_raw = stripped.split(":", 1)
            key = key.strip()
            value_raw = value_raw.strip()
            if value_raw == "":
                # Lookahead: list or map.
                next_nonempty = None
                for j in range(i + 1, len(lines)):
                    if lines[j].strip():
                        next_nonempty = lines[j].strip()
                        break
                value: dict[str, Any] | list[Any]
                value = [] if next_nonempty and next_nonempty.startswith("- ") else {}
                if isinstance(parent, dict):
                    parent[key] = value
                    stack.append((indent, value))
                    last_key_by_indent[indent] = key
            else:
                if isinstance(parent, dict):
                    parent[key] = parse_scalar(value_raw)
        i += 1
    return result


def parse_scalar(value: str) -> Any:
    value = value.strip()
    if value in {"true", "True"}:
        return True
    if value in {"false", "False"}:
        return False
    if value in {"null", "Null", "NULL", "~"}:
        return None
    if (value.startswith('"') and value.endswith('"')) or (value.startswith("'") and value.endswith("'")):
        return value[1:-1]
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        if not inner:
            return []
        return [parse_scalar(part.strip()) for part in inner.split(",")]
    if re.fullmatch(r"-?\d+", value):
        try:
            return int(value)
        except ValueError:
            pass
    return value


def dump_frontmatter(data: dict[str, Any]) -> str:
    lines = ["---"]
    for key, value in data.items():
        if isinstance(value, bool):
            rendered = "true" if value else "false"
            lines.append(f"{key}: {rendered}")
        elif isinstance(value, list):
            if not value:
                lines.append(f"{key}: []")
            else:
                lines.append(f"{key}:")
                for item in value:
                    lines.append(f"  - {quote_scalar(item)}")
        elif isinstance(value, dict):
            lines.append(f"{key}:")
            for k2, v2 in value.items():
                lines.append(f"  {k2}: {quote_scalar(v2)}")
        else:
            lines.append(f"{key}: {quote_scalar(value)}")
    lines.append("---")
    return "\n".join(lines) + "\n"


def quote_scalar(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    s = str(value)
    if s == "" or any(ch in s for ch in [":", "#", "{", "}", "[", "]", "\n"]) or s.strip() != s:
        return '"' + s.replace('"', '\\"') + '"'
    return s
