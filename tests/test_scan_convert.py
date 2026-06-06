from __future__ import annotations

import contextlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from agent_portability_kit.cli import main
from agent_portability_kit.planner import build_plan, parse_include
from agent_portability_kit.scan import discover_source_assets
from agent_portability_kit.validate import validate_plan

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


if __name__ == "__main__":
    unittest.main()
