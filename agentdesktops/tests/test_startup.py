import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from agentdesktops import server
from agentdesktops.release import management_lock


class StartupTests(unittest.TestCase):
    def test_old_frontend_uses_active_launcher_and_respects_management(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);old=root/'versions/old';old.mkdir(parents=True)
            (old/'release-layout.json').write_text('{}')
            (root/'installation.json').write_text('{}');(root/'active.json').write_text(json.dumps({'version':'new'}))
            with patch.object(server,'ROOT',old),patch.object(server,'DATA',root/'state'):
                self.assertEqual(server.boot_command(),[str(root/'AgentDesktops.exe'),'--daemon'])
                with self.assertRaisesRegex(RuntimeError,'inactive release'):
                    with server.startup_interlock(require_current=True):pass
                with management_lock(root):
                    with self.assertRaisesRegex(RuntimeError,'running'):server.boot_command()
                (root/'installation.json').unlink()
                with self.assertRaisesRegex(RuntimeError,'uninstalled'):server.boot_command()
