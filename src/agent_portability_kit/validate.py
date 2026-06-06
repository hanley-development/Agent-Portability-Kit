from __future__ import annotations

import re
import json
import tomllib
from pathlib import Path

from .emitters.common import MARKER
from .models import ArtifactKind, ConversionPlan, PlanAction, Target, ValidationResult
from .utils.frontmatter import split_frontmatter
from .utils.security import scan_text_for_secrets


def validate_plan(plan: ConversionPlan) -> ValidationResult:
    result = ValidationResult()
    seen_paths: set[str] = set()
    for gf in plan.files:
        if gf.path in seen_paths:
            result.add_error(f"Duplicate generated output path: {gf.path}")
        seen_paths.add(gf.path)
        if gf.action == PlanAction.BLOCKED:
            result.add_error(f"Refusing to overwrite user-authored file: {gf.path} ({gf.reason})")
        if gf.artifact_kind in {ArtifactKind.SKILL, ArtifactKind.AGENT} and gf.path.endswith("SKILL.md"):
            validate_skill_file(gf.path, gf.content, gf.target, result)
        if gf.copy_source_path:
            if not gf.sha256:
                result.add_error(f"Sidecar copy lacks checksum: {gf.path}")
            continue
        findings = scan_text_for_secrets(gf.content, gf.path)
        # Generated MCP snippets intentionally contain placeholder EXAMPLE_TOKEN; ignore placeholder only.
        findings = [f for f in findings if "EXAMPLE_TOKEN" not in f.redacted_preview]
        if findings:
            for finding in findings:
                result.add_error(f"Potential secret leaked in generated file {finding.path}:{finding.line} ({finding.marker})")
        if gf.path.endswith("cline-mcp-snippets.json"):
            try:
                json.loads(gf.content)
            except json.JSONDecodeError as exc:
                result.add_error(f"Invalid generated Cline MCP JSON: {exc}")
        if gf.path.endswith("codex-mcp-snippets.toml"):
            try:
                tomllib.loads(gf.content)
            except tomllib.TOMLDecodeError as exc:
                result.add_error(f"Invalid generated Codex MCP TOML: {exc}")
        if MARKER not in gf.content and gf.path not in {"portable-output/manifest.json", ".agent-portability/cline-mcp-snippets.json", ".agent-portability/codex-mcp-snippets.toml"}:
            result.add_warning(f"Generated text file lacks marker: {gf.path}")
    return result


def validate_skill_file(path: str, content: str, target: Target, result: ValidationResult) -> None:
    if not content.startswith("---"):
        result.add_error(f"Skill file does not start with YAML frontmatter: {path}")
        return
    front, _ = split_frontmatter(content)
    name = str(front.get("name") or "")
    desc = str(front.get("description") or "")
    if not name:
        result.add_error(f"Skill file missing frontmatter name: {path}")
    if not desc:
        result.add_error(f"Skill file missing frontmatter description: {path}")
    if target == Target.CLINE:
        dir_name = Path(path).parent.name
        if name != dir_name:
            result.add_error(f"Cline skill name must match directory name: {path} name={name!r} dir={dir_name!r}")
        if len(desc) > 1024:
            result.add_error(f"Cline skill description exceeds 1024 characters: {path}")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,100}", name or ""):
        result.add_warning(f"Skill name is not conservative kebab-case: {path} name={name!r}")
