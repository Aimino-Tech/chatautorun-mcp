import unittest
from mcp_contract.local.install import client_config

class ClientConfigTests(unittest.TestCase):
    def setUp(self):
        self.command = ["/path with spaces/sb11-mcp", "--runtime", "/runtime with spaces", "--actor", "local-owner"]

    def test_generic_default_preserves_executable_and_arguments(self):
        self.assertEqual(client_config(self.command), {"mcpServers":{"chatautorun":{"command":self.command[0],"args":self.command[1:]}}})

    def test_vscode(self):
        self.assertEqual(client_config(self.command, "vscode"), {"servers":{"chatautorun":{"type":"stdio","command":self.command[0],"args":self.command[1:]}}})

    def test_opencode_legacy_compatibility(self):
        entry = {"sb11":{"type":"local","command":self.command}}
        self.assertEqual(client_config(self.command, "opencode"), {"mcp":entry})
        self.assertEqual(client_config(self.command, "legacy"), {"mcp":{"servers":entry}})

    def test_invalid_client(self):
        with self.assertRaises(ValueError):
            client_config(self.command, "unknown")
