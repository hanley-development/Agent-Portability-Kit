from __future__ import annotations

import contextlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from agent_portability_kit.cli import main
from agent_portability_kit.models import ArtifactKind, Compatibility, PlanAction
from agent_portability_kit.planner import build_plan, parse_include
from agent_portability_kit.scan import discover_source_assets
from agent_portability_kit.utils.frontmatter import split_frontmatter
from agent_portability_kit.validate import validate_plan
from agent_portability_kit.writer import write_plan

FIXTURES = Path(__file__).parent / "fixtures"


class ScanConvertTests(unittest.TestCase):
    def test_scan_claude_project(self):
        root = FIXTURES / "claude_project"
        assets = discover_source_assets(root)
        self.assertEqual(len(assets), 3)
        self.assertEqual({a.kind.value for a in assets}, {"skill", "agent", "rule"})

    def test_convert_to_both_passes(self):
        root = FIXTURES / "claude_project"
        assets = discover_source_assets(root)
        plan = build_plan(root, assets, target="both", include=parse_include("skills,agents,rules"), mode="dry-run")
        validation = validate_plan(plan)
        self.assertTrue(validation.ok, validation.errors)
        paths = {f.path for f in plan.files}
        self.assertIn(".agents/skills/research/SKILL.md", paths)
        self.assertIn(".cline/skills/research/SKILL.md", paths)
        self.assertIn(".agents/AGENTS.md", paths)

    def test_duplicate_paths_are_deduplicated(self):
        root = FIXTURES / "mixed_project"
        assets = discover_source_assets(root)
        plan = build_plan(root, assets, target="both", include=parse_include("skills"), mode="dry-run")
        validation = validate_plan(plan)
        self.assertTrue(validation.ok, validation.errors)
        paths = [f.path for f in plan.files]
        self.assertEqual(len(paths), len(set(paths)))

    def test_secret_project_fails_validation(self):
        root = FIXTURES / "secret_project"
        assets = discover_source_assets(root)
        self.assertTrue(any(a.secret_findings for a in assets))
        serialized = json.dumps([asset.to_dict() for asset in assets])
        raw_payload = json.loads((root / ".cline/mcp.json").read_text(encoding="utf-8"))
        raw_values = [
            str(value)
            for server in raw_payload.get("mcpServers", {}).values()
            for value in server.get("env", {}).values()
        ]
        self.assertTrue(raw_values)
        self.assertTrue(all(value not in serialized for value in raw_values))
        plan = build_plan(root, assets, target="both", include=parse_include("mcp"), mode="dry-run")
        validation = validate_plan(plan)
        # Generated snippets should not leak the raw secret, so validation can pass.
        self.assertTrue(validation.ok, validation.errors)
        self.assertTrue(plan.secret_findings)

    def test_cli_scan_json(self):
        with tempfile.TemporaryDirectory() as td:
            dst = Path(td) / "project"
            shutil.copytree(FIXTURES / "cline_project", dst)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = main(["scan", "--source", str(dst), "--json"])
            self.assertEqual(rc, 0)
            parsed = json.loads(buf.getvalue())
            self.assertTrue(parsed)

    def test_sidecars_are_planned_for_all_targets_and_unsafe_files_are_withheld(self):
        root = FIXTURES / "claude_project"
        assets = discover_source_assets(root)
        research = next(a for a in assets if a.name == "research")
        sidecars = {s.relative_path: s for s in research.sidecars}
        self.assertFalse(sidecars["scripts/run.py"].safety_findings)
        self.assertFalse(sidecars["references/nested/guide.md"].safety_findings)
        self.assertIn("private_path", sidecars["assets/private.local.txt"].safety_findings)
        self.assertIn("secret_findings", sidecars["references/secret.txt"].safety_findings)
        self.assertIn("generated_source", sidecars["references/generated.md"].safety_findings)
        cache_sidecars = [s for s in research.sidecars if "__pycache__" in s.relative_path]
        self.assertTrue(all("excluded" in s.safety_findings for s in cache_sidecars))

        plan = build_plan(root, assets, target="neutral", include=parse_include("skills"), mode="dry-run")
        paths = {f.path for f in plan.files}
        self.assertIn("portable-output/skills/research/scripts/run.py", paths)
        self.assertIn("portable-output/skills/research/references/nested/guide.md", paths)
        self.assertNotIn("portable-output/skills/research/references/secret.txt", paths)

    def test_sidecars_generate_byte_for_byte_and_protect_existing_files(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "project"
            shutil.copytree(FIXTURES / "claude_project", root)
            binary = root / ".claude/skills/research/assets/logo.bin"
            binary.write_bytes(b"\x00\x01\x02\xff")

            assets = discover_source_assets(root)
            plan = build_plan(root, assets, target="codex", include=parse_include("skills"), mode="generate")
            validation = validate_plan(plan)
            self.assertTrue(validation.ok, validation.errors)
            result = write_plan(root, plan, validation)
            target = root / ".agents/skills/research/assets/logo.bin"
            self.assertEqual(target.read_bytes(), binary.read_bytes())
            self.assertIn(".agents/skills/research/assets/logo.bin", result.wrote_files)

            identical = build_plan(root, discover_source_assets(root), target="codex", include=parse_include("skills"), mode="dry-run")
            copied = next(f for f in identical.files if f.path.endswith("assets/logo.bin"))
            self.assertEqual(copied.action, PlanAction.SKIP)

            target.write_bytes(b"changed")
            blocked = build_plan(root, discover_source_assets(root), target="codex", include=parse_include("skills"), mode="dry-run")
            copied = next(f for f in blocked.files if f.path.endswith("assets/logo.bin"))
            self.assertEqual(copied.action, PlanAction.BLOCKED)
            approved = build_plan(
                root,
                discover_source_assets(root),
                target="codex",
                include=parse_include("skills"),
                mode="dry-run",
                approve_overwrite={".agents/skills/research/assets/logo.bin"},
            )
            copied = next(f for f in approved.files if f.path.endswith("assets/logo.bin"))
            self.assertEqual(copied.action, PlanAction.UPDATE_GENERATED)

    def test_sidecar_size_limit_is_recorded_and_not_emitted(self):
        root = FIXTURES / "claude_project"
        assets = discover_source_assets(root, max_sidecar_bytes=10)
        research = next(a for a in assets if a.name == "research")
        self.assertTrue(any("oversized" in s.safety_findings for s in research.sidecars))
        plan = build_plan(root, assets, target="codex", include=parse_include("skills"), mode="dry-run")
        self.assertFalse(any(f.copy_source_path.endswith("guide.md") for f in plan.files))

    def test_classification_routes_workflows_rules_and_skips_delegation(self):
        root = FIXTURES / "classification_project"
        assets = discover_source_assets(root)
        plan = build_plan(root, assets, target="both", include=parse_include("skills,agents,rules"), mode="dry-run")
        by_name = {a.name: a for a in plan.artifacts}
        self.assertEqual(by_name["mcp-only"].compatibility["codex"], Compatibility.MCP_REQUIRED)
        self.assertEqual(by_name["mcp-cli"].compatibility["codex"], Compatibility.PARTIAL)
        self.assertEqual(by_name["delegate"].compatibility["codex"], Compatibility.DELEGATION_REQUIRED)
        self.assertEqual(by_name["workflow"].kind, ArtifactKind.SKILL)
        self.assertEqual(by_name["guidance"].kind, ArtifactKind.RULE)
        self.assertEqual(by_name["unsafe-skill"].compatibility["codex"], Compatibility.SANITIZED_PARTIAL)
        paths = {f.path for f in plan.files}
        self.assertIn(".agents/skills/agent-workflow/SKILL.md", paths)
        self.assertIn(".clinerules/guidance.md", paths)
        self.assertFalse(any("delegate" in path for path in paths))
        self.assertTrue(any(s["path"].endswith("delegate.md") for s in plan.skipped))

    def test_target_frontmatter_is_minimal_normalized_and_secret_free(self):
        root = FIXTURES / "classification_project"
        plan = build_plan(
            root,
            discover_source_assets(root),
            target="cline",
            include=parse_include("skills,agents"),
            mode="dry-run",
        )
        validation = validate_plan(plan)
        self.assertTrue(validation.ok, validation.errors)
        workflow = next(f for f in plan.files if f.path.endswith("agent-workflow/SKILL.md"))
        front, _ = split_frontmatter(workflow.content)
        self.assertEqual(set(front), {"name", "description"})
        self.assertEqual(front["name"], "agent-workflow")
        self.assertNotIn("tools", workflow.content.split("---", 2)[1])
        unsafe = next(f for f in plan.files if f.path.endswith("unsafe-skill/SKILL.md"))
        unsafe_front, unsafe_body = split_frontmatter(unsafe.content)
        self.assertEqual(unsafe_front["description"], "Imported agent artifact.")
        self.assertNotIn("sk-thisisaverybadsecretvalue123456", unsafe.content)
        self.assertIn("[REDACTED secret-bearing source line]", unsafe_body)


if __name__ == "__main__":
    unittest.main()
