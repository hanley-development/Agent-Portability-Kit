from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .planner import build_plan, parse_include
from .report import render_inventory, render_plan, render_run
from .scan import discover_source_assets, discover_source_inventory
from .utils.files import DEFAULT_EXCLUDE_GLOBS
from .validate import validate_plan
from .writer import write_plan


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="apk", description="Agent Portability Kit: convert AI-agent skills, rules, agents, and MCP configs across Codex, Cline, and neutral formats.")
    parser.add_argument("--version", action="version", version=f"agent-portability-kit {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    scan = sub.add_parser("scan", help="Inventory portable agent assets.")
    add_common_source_args(scan)
    scan.add_argument("--json", action="store_true", help="Print JSON instead of markdown.")

    convert = sub.add_parser("convert", help="Build or apply a target conversion plan.")
    add_common_source_args(convert)
    convert.add_argument("--target", choices=["both", "codex", "cline", "neutral"], default="both")
    convert.add_argument("--include", default="skills,agents,rules,mcp", help="Comma list: skills,agents,rules,mcp,packages or all.")
    convert.add_argument("--mode", choices=["dry-run", "generate"], default="dry-run")
    convert.add_argument("--approve-overwrite", action="append", default=[], metavar="REL_PATH", help="Allow overwriting this exact repo-relative path. Repeatable.")
    convert.add_argument("--json", action="store_true", help="Print JSON instead of markdown.")

    mcp = sub.add_parser("mcp", help="MCP-focused conversion helpers.")
    mcp_sub = mcp.add_subparsers(dest="mcp_command", required=True)
    mcp_convert = mcp_sub.add_parser("convert", help="Convert MCP configs/snippets only.")
    add_common_source_args(mcp_convert)
    mcp_convert.add_argument("--target", choices=["both", "codex", "cline", "neutral"], default="both")
    mcp_convert.add_argument("--mode", choices=["dry-run", "generate"], default="dry-run")
    mcp_convert.add_argument("--secret-mode", choices=["env", "withhold"], default="env", help="Currently informational; generated snippets never include raw secrets.")
    mcp_convert.add_argument("--json", action="store_true")

    package = sub.add_parser("package", help="Package current project output as a Codex plugin skeleton.")
    add_common_source_args(package)
    package.add_argument("--format", choices=["codex-plugin"], default="codex-plugin")
    package.add_argument("--mode", choices=["dry-run", "generate"], default="dry-run")
    package.add_argument("--json", action="store_true")
    return parser


def add_common_source_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--source", default=".", help="Source root to scan.")
    parser.add_argument("--include-generated-source", action="store_true", help="Allow previously generated agent-portability-kit files as source.")
    parser.add_argument("--exclude", action="append", default=[], metavar="GLOB", help="Exclude repo-relative paths matching this glob. Repeatable.")
    parser.add_argument("--no-default-excludes", action="store_true", help="Disable built-in noisy path excludes.")
    parser.add_argument("--max-sidecar-bytes", type=int, default=5 * 1024 * 1024, metavar="BYTES", help="Maximum sidecar file size to include (default: 5242880).")


def excludes_from_args(args: argparse.Namespace) -> list[str]:
    excludes = [] if args.no_default_excludes else list(DEFAULT_EXCLUDE_GLOBS)
    excludes.extend(args.exclude or [])
    return excludes


def command_scan(args: argparse.Namespace) -> int:
    root = Path(args.source).resolve()
    assets = discover_source_assets(
        root,
        include_generated_source=args.include_generated_source,
        exclude_globs=excludes_from_args(args),
        max_sidecar_bytes=args.max_sidecar_bytes,
    )
    if args.json:
        print(json.dumps([a.to_dict() for a in assets], indent=2, sort_keys=True))
    else:
        print(render_inventory(assets), end="")
    return 0


def command_convert(args: argparse.Namespace) -> int:
    root = Path(args.source).resolve()
    inventory = discover_source_inventory(
        root,
        secret_mode=getattr(args, "secret_mode", "env"),
        include_generated_source=args.include_generated_source,
        exclude_globs=excludes_from_args(args),
        max_sidecar_bytes=args.max_sidecar_bytes,
    )
    plan = build_plan(root, inventory.assets, mcp_servers=inventory.mcp_servers, target=args.target, include=parse_include(args.include), mode=args.mode, approve_overwrite=set(args.approve_overwrite or []))
    plan.warnings.extend(
        f"{item.code}:{item.path}:{item.entry}:{item.message}"
        for item in inventory.diagnostics
    )
    validation = validate_plan(plan)
    if args.mode == "generate":
        result = write_plan(root, plan, validation)
        if args.json:
            print(json.dumps(result.to_dict(), indent=2, sort_keys=True))
        else:
            print(render_run(result), end="")
        return 0 if result.validation.ok else 2
    if args.json:
        print(json.dumps({"plan": plan.to_dict(), "validation": validation.to_dict()}, indent=2, sort_keys=True))
    else:
        print(render_plan(plan, validation), end="")
    return 0 if validation.ok else 2


def command_package(args: argparse.Namespace) -> int:
    root = Path(args.source).resolve()
    # Package skeleton is generated as ordinary files. It is intentionally simple in v0.1.
    from .models import ArtifactKind, ConversionPlan, GeneratedFile, Target
    from .validate import validate_plan
    plugin_json = '''{
  "name": "agent-portability-kit",
  "version": "0.2.0",
  "description": "Convert AI agent skills, rules, agents, and MCP configs across Codex and Cline.",
  "skills": "./skills/"
}
'''
    skill_md = '''---
name: agent-portability-kit
description: Convert AI agent skills, rules, agents, and MCP server configs into Codex, Cline, or neutral portable outputs.
---
<!-- AUTO-GENERATED by agent-portability-kit | Source: package command | 0.2.0 -->

# Agent Portability Kit

Use the bundled Python CLI:

```bash
python -m agent_portability_kit scan --source .
python -m agent_portability_kit convert --source . --target both --mode dry-run
```
'''
    plan = ConversionPlan(str(root), [Target.CODEX], args.mode)
    plan.files = [
        GeneratedFile(".codex-plugin/plugin.json", plugin_json, "plugin", ArtifactKind.PACKAGE, Target.CODEX),
        GeneratedFile("skills/agent-portability-kit/SKILL.md", skill_md, "skill", ArtifactKind.SKILL, Target.CODEX),
    ]
    from .planner import apply_file_actions
    apply_file_actions(root, plan.files, set())
    validation = validate_plan(plan)
    if args.mode == "generate":
        result = write_plan(root, plan, validation)
        if args.json:
            print(json.dumps(result.to_dict(), indent=2, sort_keys=True))
        else:
            print(render_run(result), end="")
        return 0 if result.validation.ok else 2
    if args.json:
        print(json.dumps({"plan": plan.to_dict(), "validation": validation.to_dict()}, indent=2, sort_keys=True))
    else:
        print(render_plan(plan, validation), end="")
    return 0 if validation.ok else 2


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "scan":
        return command_scan(args)
    if args.command == "convert":
        return command_convert(args)
    if args.command == "mcp" and args.mcp_command == "convert":
        args.include = "mcp"
        args.approve_overwrite = []
        return command_convert(args)
    if args.command == "package":
        return command_package(args)
    parser.error("unknown command")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
