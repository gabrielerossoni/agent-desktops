import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from agentdesktops.apps import discover
from agentdesktops.policy import ApplicationPolicy,grant
from agentdesktops.tests.test_policy import gui_exe


class AppDiscoveryTests(unittest.TestCase):
    def test_discovery_deduplicates_and_does_not_grant_or_launch(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);app=gui_exe(root/'Editor.exe');unknown=gui_exe(root/'Other.exe')
            terminal=gui_exe(root/'powershell.exe');grant(root/'state',app)
            policy=ApplicationPolicy(root/'state');before=policy.path.read_bytes()
            with patch('agentdesktops.apps.registered',return_value=[app,app,unknown,terminal,root/'missing.exe']):
                result=discover(policy)
            self.assertEqual([(a['displayName'],a['allowed']) for a in result],[('Editor',True),('Other',False)])
            self.assertEqual(policy.path.read_bytes(),before)
            app.write_bytes(app.read_bytes()+b'changed')
            with patch('agentdesktops.apps.registered',return_value=[app]):
                self.assertFalse(discover(policy)[0]['allowed'])
