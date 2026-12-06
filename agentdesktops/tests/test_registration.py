import unittest

from scripts.register_codex import configure


class RegistrationTests(unittest.TestCase):
    def test_preserves_unrelated_table_bytes_and_is_idempotent(self):
        original = '# Keep this comment\r\nmodel = "unchanged"\r\n[mcp_servers.node_repl]\r\nargs = ["--literal", "C:\\\\path"]\r\n'
        expected = {"command": "python", "args": ["server.py"], "enabled": True}
        configured = configure(original, expected)
        self.assertIn(original.rstrip("\r\n"), configured)
        self.assertEqual(configure(configured, expected), configured)

    def test_updates_only_our_existing_table(self):
        original = '[mcp_servers.agent-desktops]\ncommand="old"\nargs=[]\n\n[mcp_servers.other]\nargs=["keep"]\n'
        expected = {"command": "python", "args": ["server.py"]}
        configured = configure(original, expected)
        self.assertTrue(configured.endswith('[mcp_servers.other]\nargs=["keep"]\n'))
        self.assertIn('command = "python"', configured)


if __name__ == "__main__":
    unittest.main()
