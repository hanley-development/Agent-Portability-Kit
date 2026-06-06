from __future__ import annotations

import unittest
from pathlib import Path

from agent_portability_kit.models import McpTransport
from agent_portability_kit.scan import discover_source_inventory

FIXTURES = Path(__file__).parent / "fixtures"


class McpImporterTests(unittest.TestCase):
    def test_codex_imports_stdio_http_and_normalizes_secret(self):
        inventory = discover_source_inventory(
            FIXTURES / "codex_mcp_project",
            secret_mode="env",
        )

        by_name = {server.name: server for server in inventory.mcp_servers}
        self.assertEqual(by_name["files"].transport, McpTransport.STDIO)
        self.assertEqual(by_name["files"].env, {"LOG_LEVEL": "info"})
        self.assertIn("FILES_API_TOKEN", by_name["files"].env_vars)
        self.assertEqual(by_name["remote"].transport, McpTransport.HTTP)
        self.assertEqual(by_name["remote"].bearer_token_env_var, "REMOTE_MCP_TOKEN")
        self.assertNotIn("codex-secret-canary", str(inventory.to_dict()))

    def test_cline_keeps_valid_sibling_and_reports_invalid_entry(self):
        inventory = discover_source_inventory(
            FIXTURES / "cline_mcp_project",
            secret_mode="withhold",
        )

        self.assertEqual([server.name for server in inventory.mcp_servers], ["search"])
        search = inventory.mcp_servers[0]
        self.assertEqual(search.auto_approve, ["search"])
        self.assertNotIn("CLINE", " ".join(search.env_vars))
        self.assertTrue(any(d.entry == "broken" for d in inventory.diagnostics))
        self.assertNotIn("cline-secret-canary", str(inventory.to_dict()))


if __name__ == "__main__":
    unittest.main()
