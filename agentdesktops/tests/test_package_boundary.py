from pathlib import Path
import tempfile
import unittest
import json
from scripts.build_release import included,compact_notices


class PackageBoundaryTests(unittest.TestCase):
    def test_private_and_linked_files_never_enter_corresponding_source(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            for name in ('sdk/client.mjs','agentdesktops/broker.py','sdk/.env','sdk/token.pem','sdk/profile.sqlite','sdk/runtime.json','sdk/node_modules/private/index.js','sdk/browser-profiles/state.txt','sdk/.env.example'):
                file=root/name;file.parent.mkdir(parents=True,exist_ok=True);file.write_text('fixture')
            self.assertEqual(sorted(p.relative_to(root).as_posix() for p in root.rglob('*') if included(p,root)),['agentdesktops/broker.py','sdk/.env.example','sdk/client.mjs'])

    def test_notices_keep_contents_and_original_identity_with_short_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            for name in ('rust/package/deep/license.txt','ProtoInput/license.txt','rust-toolchain/LICENSE'):
                path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b'license text')
            compact_notices(root)
            index=json.loads((root/'notice-index.json').read_text())
            self.assertEqual(len(index),3);self.assertEqual(len(set(index.values())),1)
            for value in index.values():
                self.assertLess(len(value),48);self.assertEqual((root/value).read_bytes(),b'license text')
