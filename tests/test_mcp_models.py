from __future__ import annotations

import unittest

from agent_portability_kit.models import (
    Diagnostic,
    McpTransport,
    PortableMcpServer,
    SourceInventory,
    SourcePlatform,
)


class PortableMcpServerTests(unittest.TestCase):
    def test_stdio_and_http_shapes_serialize_explicitly(self):
        stdio = PortableMcpServer(
            name="files",
            transport=McpTransport.STDIO,
            command="python",
            args=["-m", "files_server"],
            env={"LOG_LEVEL": "info"},
            env_vars=["FILES_TOKEN"],
            source_platform=SourcePlatform.CODEX,
            source_path=".codex/config.toml",
        )
        http = PortableMcpServer(
            name="remote",
            transport=McpTransport.HTTP,
            url="https://example.invalid/mcp",
            bearer_token_env_var="REMOTE_TOKEN",
            source_platform=SourcePlatform.CODEX,
            source_path=".codex/config.toml",
        )

        self.assertEqual(stdio.to_dict()["transport"], "stdio")
        self.assertEqual(stdio.to_dict()["command"], "python")
        self.assertNotIn("url", stdio.to_dict())
        self.assertEqual(http.to_dict()["transport"], "http")
        self.assertNotIn("command", http.to_dict())

    def test_mixed_transport_shape_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "stdio"):
            PortableMcpServer(
                name="mixed",
                transport=McpTransport.STDIO,
                command="python",
                url="https://example.invalid/mcp",
            )

    def test_secret_bearing_static_env_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "secret"):
            PortableMcpServer(
                name="unsafe",
                transport=McpTransport.STDIO,
                command="python",
                env={"API_TOKEN": "raw-secret-value"},
            )

    def test_inventory_contains_servers_and_diagnostics(self):
        inventory = SourceInventory(
            mcp_servers=[
                PortableMcpServer(
                    name="files",
                    transport=McpTransport.STDIO,
                    command="python",
                )
            ],
            diagnostics=[
                Diagnostic(
                    code="mcp.invalid",
                    message="Invalid sibling",
                    path=".cline/mcp.json",
                    entry="broken",
                )
            ],
        )

        payload = inventory.to_dict()
        self.assertEqual(payload["mcp_servers"][0]["name"], "files")
        self.assertEqual(payload["diagnostics"][0]["entry"], "broken")


if __name__ == "__main__":
    unittest.main()
