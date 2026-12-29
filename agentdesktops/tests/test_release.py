import hashlib
import json
from pathlib import Path
import tempfile
import tomllib
import unittest
from agentdesktops.release import activate,uninstall,verify,commit_files,recover_transaction
from unittest.mock import patch


def fixture(base,version):
    source=base/version;source.mkdir()
    names=['AgentDesktops.exe','agentdesktops-mcp.py','python/python.exe','python/python314.dll',
        'runtime/protoinputmultiplex.exe','runtime/VirtualDesktopAccessor.dll','runtime/guards/guard64.dll',
        'agentdesktops/server.py','agentdesktops/release.py','sdk/client.mjs','skills/agent-desktops/SKILL.md']
    files={}
    for name in names:
        path=source/name;path.parent.mkdir(parents=True,exist_ok=True)
        content=(('# AgentDesktops computer use\n__AGENTDESKTOPS_HOME__' if name.endswith('SKILL.md') else name)+version).encode()
        path.write_bytes(content);files[name]=hashlib.sha256(content).hexdigest()
    (source/'release-manifest.json').write_text(json.dumps({'version':version,'files':files}))
    return source


class ReleaseTests(unittest.TestCase):
    def test_only_verified_files_are_staged(self):
        from agentdesktops.release import stage
        with tempfile.TemporaryDirectory() as temporary:
            base=Path(temporary)
            source=fixture(base,'0.2.0-stage')
            (source/'python/extra.py').write_text('local file')
            installed, manifest=stage(source,base/'installed')
            self.assertFalse((installed/'python/extra.py').exists())
            self.assertEqual(verify(installed),manifest)
            manifest['files']['sdk/../AgentDesktops.exe']=manifest['files']['AgentDesktops.exe']
            (source/'release-manifest.json').write_text(json.dumps(manifest))
            with self.assertRaisesRegex(RuntimeError,'Invalid release path'):
                verify(source)

    def test_03_requires_native_helper_and_stable_adapters_rollback_cleanly(self):
        with tempfile.TemporaryDirectory() as temporary:
            base=Path(temporary);new=fixture(base,'0.3.0-test');root=base/'installed';home=base/'home'
            with self.assertRaisesRegex(RuntimeError,'Incomplete'):verify(new)
            manifest=json.loads((new/'release-manifest.json').read_text())
            for name in ('runtime/guards/agentdesktops-uia.exe','sdk/window-client.mjs','sdk/computer-driver.mjs'):
                path=new/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(name.encode())
                manifest['files'][name]=hashlib.sha256(path.read_bytes()).hexdigest()
            (new/'release-manifest.json').write_text(json.dumps(manifest))
            activate(new,root,home)
            for name in ('window-client.mjs','computer-driver.mjs'):
                self.assertIn('0.3.0-test',(root/'sdk'/name).read_text())
            old=fixture(base,'0.2.0-old');activate(old,root,home)
            self.assertFalse((root/'sdk/window-client.mjs').exists())
            self.assertFalse((root/'sdk/computer-driver.mjs').exists())

    def test_user_changed_stable_sdk_is_preserved(self):
        with tempfile.TemporaryDirectory() as temporary:
            base=Path(temporary);one=fixture(base,'0.2.0-one');two=fixture(base,'0.2.0-two');root=base/'installed';home=base/'home'
            activate(one,root,home);path=root/'sdk/client.mjs';path.write_text('user change')
            with self.assertRaisesRegex(RuntimeError,'SDK'):activate(two,root,home)
            self.assertEqual(path.read_text(),'user change')

    def test_service_starts_after_maintenance_lock_is_released(self):
        from agentdesktops.release import management_lock
        with tempfile.TemporaryDirectory() as temporary:
            base=Path(temporary);root=base/'installed';source=fixture(base,'0.2.0-start');calls=[]
            def start(*args,**kwargs):
                with management_lock(root):calls.append(args[0])
            with patch('agentdesktops.release.subprocess.Popen',side_effect=start),patch('agentdesktops.release.startup'):
                activate(source=source,root=root,home=base/'home',start=True)
            self.assertEqual(calls,[[str(root/'AgentDesktops.exe'),'--service']])

    def test_interrupted_activation_rolls_back_without_overwriting_user_edits(self):
        with tempfile.TemporaryDirectory() as temporary:
            base=Path(temporary);one,two=base/'one',base/'two';one.write_bytes(b'old1');two.write_bytes(b'old2')
            from agentdesktops.release import atomic
            def failing(path,content):
                if Path(path)==two and content==b'new2':raise OSError('simulated disk failure')
                return atomic(path,content)
            with patch('agentdesktops.release.atomic',side_effect=failing):
                with self.assertRaises(OSError):commit_files(base/'state',{one:b'new1',two:b'new2'})
            self.assertEqual(one.read_bytes(),b'old1');self.assertEqual(two.read_bytes(),b'old2')

    def test_install_update_rollback_uninstall_preserve_unrelated_changes(self):
        with tempfile.TemporaryDirectory() as temporary:
            base=Path(temporary);root=base/'installed';home=base/'home'
            config=home/'.codex/config.toml';config.parent.mkdir(parents=True)
            original='model = "existing-model"\n[hooks]\ntrust = "preserve"\n[mcp_servers.agent-desktops]\ncommand = "old-runtime"\n'
            config.write_text(original)
            skill=home/'.agents/skills/agent-desktops/SKILL.md';skill.parent.mkdir(parents=True);skill.write_text('Previous local skill')
            one,two=fixture(base,'0.2.0-test1'),fixture(base,'0.2.0-test2')
            activate(one,root,home)
            self.assertIn(root.resolve().as_posix(),skill.read_text())
            self.assertNotIn('__AGENTDESKTOPS_HOME__',skill.read_text())
            config.write_text(config.read_text().replace('existing-model','user-updated-model'))
            activate(two,root,home)
            self.assertEqual(json.loads((root/'active.json').read_text())['version'],'0.2.0-test2')
            activate(root/'versions/0.2.0-test1',root,home)
            uninstall(root,home)
            self.assertEqual(tomllib.loads(config.read_text())['model'],'user-updated-model')
            self.assertEqual(tomllib.loads(config.read_text())['mcp_servers']['agent-desktops']['command'],'old-runtime')
            self.assertEqual(skill.read_text(),'Previous local skill')
            activate(two,root,home)
            uninstall(root,home)
            self.assertEqual(skill.read_text(),'Previous local skill')

    def test_intervening_user_edit_is_never_the_new_transaction_baseline(self):
        with tempfile.TemporaryDirectory() as temporary:
            base=Path(temporary);path=base/'settings';path.write_bytes(b'original')
            before=path.read_bytes();path.write_bytes(b'user edited')
            with self.assertRaisesRegex(RuntimeError,'changed since'):
                commit_files(base/'state',{path:b'computed from original'},expected={path:before})
            self.assertEqual(path.read_bytes(),b'user edited')

    def test_same_version_different_payload_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            base=Path(temporary);one=fixture(base,'0.2.0-same');root=base/'installed';home=base/'home'
            activate(one,root,home)
            path=one/'agentdesktops/server.py';path.write_text('different payload')
            manifest=json.loads((one/'release-manifest.json').read_text());manifest['files']['agentdesktops/server.py']=hashlib.sha256(path.read_bytes()).hexdigest()
            (one/'release-manifest.json').write_text(json.dumps(manifest))
            with self.assertRaisesRegex(RuntimeError,'Same-version'):activate(one,root,home)

    def test_tampering_and_active_jobs_prevent_activation(self):
        with tempfile.TemporaryDirectory() as temporary:
            base=Path(temporary);source=fixture(base,'0.2.0-test');root=base/'installed'
            (root/'state').mkdir(parents=True);(root/'state/jobs.json').write_text('[{"state":"paused"}]')
            with self.assertRaisesRegex(RuntimeError,'jobs exist'):activate(source,root,base/'home')
            self.assertFalse((root/'active.json').exists())
            (source/'agentdesktops/server.py').write_text('tampered')
            with self.assertRaisesRegex(RuntimeError,'hash mismatch'):verify(source)


if __name__=='__main__':unittest.main()
