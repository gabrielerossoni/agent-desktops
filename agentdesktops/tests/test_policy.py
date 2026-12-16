import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import Mock,patch
from agentdesktops.policy import ApplicationPolicy,grant,set_mode
from agentdesktops.broker import Broker


def gui_exe(path):
    raw=bytearray(512);raw[:2]=b'MZ';struct.pack_into('<I',raw,60,128);raw[128:132]=b'PE\0\0'
    struct.pack_into('<H',raw,152,0x20b);struct.pack_into('<H',raw,220,2);path.write_bytes(raw)
    return path


class PolicyTests(unittest.TestCase):
    def test_all_gui_accepts_new_apps_and_updates_without_hash_grants(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);app=gui_exe(root/'editor.exe')
            set_mode(root/'state','all_gui');policy=ApplicationPolicy(root/'state')
            policy.authorize_launch(str(app),[])
            app.write_bytes(app.read_bytes()+b'updated')
            policy.authorize_launch(str(app),[])
            system_app=gui_exe(root/'regedit.exe')
            policy.authorize_launch(str(system_app),[])
            self.assertEqual(policy.configuration()['allow'],[])

    def test_all_gui_preserves_explicit_denies_and_existing_grants(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);app=gui_exe(root/'editor.exe');grant(root/'state',app)
            policy=ApplicationPolicy(root/'state');data=policy.configuration()
            data['deny']=[str(app)];policy.path.write_text(json.dumps(data))
            set_mode(root/'state','all_gui')
            with self.assertRaisesRegex(PermissionError,'explicitly denied'):policy.authorize_launch(str(app),[])
            self.assertEqual(len(policy.configuration()['allow']),1)
            self.assertEqual(policy.configuration()['deny'],[str(app)])
            with self.assertRaises(ValueError):set_mode(root/'state','invalid')
            self.assertEqual(policy.configuration()['mode'],'all_gui')

    def test_all_gui_still_requires_gui_and_owned_normal_session(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);app=gui_exe(root/'editor.exe');set_mode(root/'state','all_gui')
            policy=ApplicationPolicy(root/'state')
            for arguments in [['--no-sandbox'],['--disable-web-security']]:
                with self.assertRaises(PermissionError):policy.authorize_launch(str(app),arguments)
            console=root/'console.exe';console.write_bytes(app.read_bytes())
            raw=bytearray(console.read_bytes());struct.pack_into('<H',raw,220,3);console.write_bytes(raw)
            with self.assertRaisesRegex(PermissionError,'GUI'):policy.authorize_launch(str(console),[])
            with patch('agentdesktops.policy.running_instances',return_value=[12]):
                with self.assertRaisesRegex(PermissionError,'instance'):policy.authorize_launch(str(app),[])
            info={'path':str(app),'elevated':True,'ui_access':False,'same_session':True}
            with patch('agentdesktops.policy.process_security',return_value=info):
                with self.assertRaises(PermissionError):policy.authorize_target(10,'creation')

    def test_trusted_fixture_cannot_be_replaced_or_added_by_filename(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);app=gui_exe(root/'fixture-probe64.exe')
            policy=ApplicationPolicy(root/'state',fixtures={app:hashlib.sha256(app.read_bytes()).hexdigest()})
            policy.authorize_launch(str(app),[])
            app.write_bytes(app.read_bytes()+b'changed')
            with self.assertRaises(PermissionError):policy.authorize_launch(str(app),[])
            other=gui_exe(root/'another-probe64.exe')
            with self.assertRaises(PermissionError):policy.authorize_launch(str(other),[])

    def test_unknown_hash_changed_and_denied_apps_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);app=gui_exe(root/'app.exe');policy=ApplicationPolicy(root/'state')
            with self.assertRaises(PermissionError):policy.authorize_launch(str(app),[])
            grant(root/'state',app);policy.authorize_launch(str(app),[])
            app.write_bytes(app.read_bytes()+b'changed')
            with self.assertRaisesRegex(PermissionError,'changed'):policy.authorize_launch(str(app),[])
            grant(root/'state',app)
            data=json.loads(policy.path.read_text());data['deny']=[str(app.resolve())];policy.path.write_text(json.dumps(data))
            with self.assertRaisesRegex(PermissionError,'denied'):policy.authorize_launch(str(app),[])

    def test_no_terminal_admin_sandbox_bypass_or_shell_shorthand(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);app=gui_exe(root/'app.exe');grant(root/'state',app);policy=ApplicationPolicy(root/'state')
            for arguments in [['--no-sandbox'],['--disable-web-security'],['--NO-SANDBOX'],['/disable-web-security'],['-no-sandbox=true']]:
                with self.assertRaises(PermissionError):policy.authorize_launch(str(app),arguments)
            with self.assertRaises(ValueError):policy.authorize_launch('app.exe',[])
            terminal=gui_exe(root/'powershell.exe')
            with self.assertRaises(PermissionError):grant(root/'state',terminal)
            with self.assertRaises(PermissionError):policy.authorize_launch(str(terminal),[])

    def test_failed_authorization_does_not_create_empty_desktop(self):
        broker=Broker.__new__(Broker);broker.policy=Mock();broker.policy.authorize_launch.side_effect=PermissionError('denied')
        broker.acquire=Mock()
        with self.assertRaises(PermissionError):broker.dispatch({'operation':'launch','activity':'denied','executable':'app.exe','arguments':[]})
        broker.acquire.assert_not_called()

    def test_elevated_or_cross_session_target_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);app=gui_exe(root/'app.exe');grant(root/'state',app);policy=ApplicationPolicy(root/'state')
            for extra in ({'elevated':True},{'ui_access':True},{'same_session':False}):
                info={'path':str(app),'elevated':False,'ui_access':False,'same_session':True,**extra}
                with patch('agentdesktops.policy.process_security',return_value=info):
                    with self.assertRaises(PermissionError):policy.authorize_target(10,'creation')

    def test_existing_unowned_non_browser_instance_is_not_reused(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);app=gui_exe(root/'editor.exe');grant(root/'state',app);policy=ApplicationPolicy(root/'state')
            with patch('agentdesktops.policy.running_instances',return_value=[12]):
                with self.assertRaisesRegex(PermissionError,'instance'):policy.authorize_launch(str(app),[])
                policy.authorize_launch(str(app),[],_target=True)
