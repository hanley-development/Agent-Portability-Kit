from __future__ import annotations

import json
import unittest
from pathlib import Path

from agent_portability_kit.models import McpTransport, PortableMcpServer
from agent_portability_kit.planner import build_plan, compare_mcp_servers
from agent_portability_kit.scan import discover_source_inventory
from agent_portability_kit.validate import validate_plan
from agent_portability_kit.report import render_plan

FIXTURES = Path(__file__).parent / "fixtures"


class McpConversionTests(unittest.TestCase):
    def test_merge_comparison_classifies_without_mutating_inputs(self):
        current = PortableMcpServer(
            name="same",
            transport=McpTransport.STDIO,
            command="python",
        )
        changed = PortableMcpServer(
            name="same",
            transport=McpTransport.STDIO,
            command="uv",
        )
        added = PortableMcpServer(
            name="new",
            transport=McpTransport.STDIO,
            command="python",
        )
        http = PortableMcpServer(
            name="remote",
            transport=McpTransport.HTTP,
            url="https://example.invalid/mcp",
        )

        operations = compare_mcp_servers(
            [current],
            [current, changed, added, http],
            target="cline",
        )

        self.assertEqual(
            [(item.name, item.operation) for item in operations],
            [
                ("new", "add"),
                ("remote", "unsupported"),
                ("same", "unchanged"),
                ("same", "conflict"),
            ],
        )
        self.assertEqual(current.command, "python")

    def test_mcp_only_conversion_emits_native_files_without_agents_guide(self):
        root = FIXTURES / "codex_mcp_project"
        inventory = discover_source_inventory(root, secret_mode="env")
        plan = build_plan(
            root,
            inventory.assets,
            mcp_servers=inventory.mcp_servers,
            target="both",
            include={"mcp"},
            mode="dry-run",
        )
        validation = validate_plan(plan)

        self.assertTrue(validation.ok, validation.errors)
        paths = {generated.path for generated in plan.files}
        self.assertIn(".agent-portability/codex-mcp-snippets.toml", paths)
        self.assertIn(".agent-portability/cline-mcp-snippets.json", paths)
        self.assertNotIn(".agents/AGENTS.md", paths)
        combined = "\n".join(generated.content for generated in plan.files)
        self.assertIn('command = "python"', combined)
        self.assertIn("FILES_API_TOKEN", combined)
        self.assertNotIn("codex-secret-canary", combined)

        cline = next(
            generated
            for generated in plan.files
            if generated.path.endswith("cline-mcp-snippets.json")
        )
        parsed = json.loads(cline.content)
        self.assertIn("files", parsed["mcpServers"])
        report = render_plan(plan, validation)
        self.assertIn("- mcp_server: 2", report)


if __name__ == "__main__":
    unittest.main()
