import json
from pathlib import Path
import subprocess
import tempfile
import tomllib
import unittest
import hashlib
import shutil
import zipfile
from agentdesktops.tests.test_release import fixture
from scripts.package_downloads import package
from scripts.check_skill_evidence import check
from agentdesktops.release import activate, uninstall
from unittest.mock import patch
from agentdesktops import server

ROOT = Path(__file__).resolve().parents[2]


class DistributionTests(unittest.TestCase):
    def test_generic_mailbox_uses_installed_metadata_without_codex_paths(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);(root/'sdk').mkdir()
            exchange=root/'state/exchange'
            (root/'sdk/runtime.json').write_text(json.dumps({'exchangeDir':str(exchange)}))
            with patch.object(server,'ROOT',root),patch.dict('os.environ',{'AGENTDESKTOPS_EXCHANGE_DIR':''}):
                self.assertEqual(server.mailbox_directory(),exchange)

    def test_source_archive_filter_uses_its_explicit_root(self):
        from scripts.build_release import source_archive_files
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            for name in ('crates/main.rs','sdk/client.mjs','sdk/runtime.json','crates/private.key','Cargo.lock',
                         'vendor/local.dll','vendor/test.exe','patches/backend.patch','agentdesktops-mcp.py','LICENSE'):
                path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b'example')
            self.assertEqual({p.relative_to(root).as_posix() for p in source_archive_files(root)},
                             {'crates/main.rs','sdk/client.mjs','Cargo.lock','patches/backend.patch','agentdesktops-mcp.py','LICENSE'})

    def test_mcp_export_preserves_space_paths_and_writes_no_settings(self):
        with tempfile.TemporaryDirectory() as temporary:
            runtime = Path(temporary) / 'Runtime città 日本'
            runtime.mkdir()
            (runtime / 'AgentDesktops.exe').write_bytes(b'not executed')
            (runtime / 'installation.json').write_text('{}')
            (runtime / 'active.json').write_text('{}')
            before = sorted(p.name for p in runtime.iterdir())
            command = ['powershell', '-NoProfile', '-File',
                str(ROOT / 'scripts/Get-McpConfig.ps1'), '-RuntimeDirectory', str(runtime)]
            output = subprocess.check_output(command, encoding='utf-8')
            config = json.loads(output)['mcpServers']['agent-desktops']
            self.assertEqual(config['command'], str(runtime / 'AgentDesktops.exe'))
            self.assertEqual(config['args'], [])
            self.assertEqual(config['env']['AGENTDESKTOPS_STATE_DIR'], str(runtime / 'state'))
            for fmt in ('vscode','toml','server'):
                data = subprocess.check_output(command + ['-Format',fmt], encoding='utf-8')
                if fmt == 'toml':
                    self.assertEqual(tomllib.loads(data)['mcp_servers']['agent-desktops'],config)
                elif fmt == 'vscode':
                    self.assertEqual(json.loads(data)['servers']['agent-desktops'],dict(config,type='stdio'))
                else:
                    self.assertEqual(json.loads(data),config)
            self.assertEqual(before, sorted(p.name for p in runtime.iterdir()))

    def test_mcp_export_rejects_source_checkout(self):
        result = subprocess.run(['powershell', '-NoProfile', '-File',
            str(ROOT / 'scripts/Get-McpConfig.ps1'), '-RuntimeDirectory', str(ROOT)], capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b'activated AgentDesktops', result.stderr)

    def test_generic_activation_upgrade_and_uninstall_preserve_all_client_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            base=Path(temporary); home=base/'home'; root=base/'installed'
            files={home/'.codex/config.toml':b'user config',home/'.agents/skills/agent-desktops/SKILL.md':b'custom skill',
                   home/'.claude/settings.json':b'{"untouched":true}'}
            for path,content in files.items():
                path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(content)
            one=fixture(base,'0.2.0-one'); two=fixture(base,'0.2.0-two')
            first=activate(one,root,home,integration='mcp')
            self.assertFalse(first['client_settings_changed'])
            self.assertEqual(Path(first['mcpServers']['agent-desktops']['command']).resolve(),(root/'AgentDesktops.exe').resolve())
            activate(two,root,home,integration='mcp')
            journal=json.loads((root/'installation.json').read_text())
            self.assertEqual(journal['previous_version'],'0.2.0-one')
            activate(root/'versions'/journal['previous_version'],root,home,integration='mcp')
            self.assertEqual(json.loads((root/'active.json').read_text())['version'],'0.2.0-one')
            uninstall(root,home)
            self.assertFalse((root/'installation.json').exists())
            self.assertEqual({p:p.read_bytes() for p in files},files)

    def test_installation_mode_cannot_silently_change(self):
        with tempfile.TemporaryDirectory() as temporary:
            base=Path(temporary);root=base/'installed';home=base/'home';source=fixture(base,'0.2.0-one')
            activate(source,root,home,integration='mcp')
            with self.assertRaisesRegex(RuntimeError,'integration differs'):activate(source,root,home)
            self.assertFalse((home/'.codex').exists())

    def test_generic_migration_does_not_offer_old_codex_only_rollback(self):
        with tempfile.TemporaryDirectory() as temporary:
            base=Path(temporary);root=base/'installed';home=base/'home'
            old=fixture(base,'0.2.0-codex');new=fixture(base,'0.2.0-generic')
            activate(old,root,home)
            uninstall(root,home)
            self.assertTrue((root/'active.json').exists())
            result=activate(new,root,home,integration='mcp')
            self.assertIsNone(result['previous_version'])
            self.assertIsNone(json.loads((root/'installation.json').read_text())['previous_version'])

    def runtime(self, base):
        runtime = fixture(base, '0.2.0-test')
        shutil.copytree(ROOT / 'skills/agent-desktops', runtime / 'skills/agent-desktops', dirs_exist_ok=True)
        manifest_path = runtime / 'release-manifest.json'
        manifest = json.loads(manifest_path.read_text())
        for path in (runtime / 'skills').rglob('*'):
            if path.is_file():
                manifest['files'][path.relative_to(runtime).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
        manifest_path.write_text(json.dumps(manifest))
        return runtime

    def test_packages_are_reproducible_complete_and_exclude_state(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            runtime = self.runtime(base)
            (runtime / 'private-test-token.log').write_text('never ship this')
            a, b = base / 'a', base / 'b'
            package(runtime, a, 'v0.3.1')
            package(runtime, b, 'v0.3.1')
            self.assertEqual({p.name: p.read_bytes() for p in a.iterdir()}, {p.name: p.read_bytes() for p in b.iterdir()})
            with zipfile.ZipFile(a / 'AgentDesktops-windows-x64.zip') as archive:
                self.assertNotIn('private-test-token.log', archive.namelist())
                self.assertIn('release-manifest.json', archive.namelist())
            with zipfile.ZipFile(a / 'agent-desktops-skill.zip') as archive:
                self.assertEqual(set(archive.namelist()), {'agent-desktops/SKILL.md', 'agent-desktops/LICENSE'})
                self.assertEqual(archive.read('agent-desktops/SKILL.md'), (ROOT / 'skills/agent-desktops/SKILL.md').read_bytes())
            for line in (a / 'SHA256SUMS').read_text().splitlines():
                sha, name = line.split('  ')
                self.assertEqual(sha, hashlib.sha256((a / name).read_bytes()).hexdigest())
            with self.assertRaisesRegex(ValueError, 'already exist'):
                package(runtime, a, 'v0.3.1')

    def test_packager_rejects_tampered_runtime(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            runtime = self.runtime(base)
            (runtime / 'AgentDesktops.exe').write_bytes(b'tampered')
            with self.assertRaisesRegex(RuntimeError, 'hash mismatch'):
                package(runtime, base / 'out', 'v0.3.1')
            self.assertFalse((base / 'out').exists())

    def test_changed_skill_cannot_reuse_clean_evidence(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            shutil.copytree(ROOT / 'skills', root / 'skills')
            shutil.copytree(ROOT / 'docs/security', root / 'docs/security')
            check(root)
            with (root / 'skills/agent-desktops/SKILL.md').open('a') as handle:
                handle.write('\nchanged')
            with self.assertRaisesRegex(ValueError, 'stale'):
                check(root)
