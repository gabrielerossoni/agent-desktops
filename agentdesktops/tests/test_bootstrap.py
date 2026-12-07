import hashlib
from pathlib import Path
import tempfile
import unittest
import zipfile
from agentdesktops.bootstrap import fetch,extract_zip,merge_tree


class BootstrapTests(unittest.TestCase):
    def test_cached_asset_is_verified_and_corrupt_file_never_executed_or_replaced(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);source=root/'asset.exe';source.write_bytes(b'known')
            spec={'name':'asset.exe','url':'https://github.com/example/file','sha256':hashlib.sha256(b'known').hexdigest()}
            self.assertEqual(fetch(spec,root),source)
            source.write_bytes(b'changed')
            with self.assertRaisesRegex(RuntimeError,'hash'):fetch(spec,root)
            self.assertEqual(source.read_bytes(),b'changed')

    def test_zip_traversal_is_rejected_before_writing_outside_the_target(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);archive=root/'archive.zip'
            with zipfile.ZipFile(archive,'w') as stream:stream.writestr('../outside','bad')
            with self.assertRaises(ValueError):extract_zip(archive,root/'output')
            self.assertFalse((root/'outside').exists())

    def test_existing_modified_native_runtime_is_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);source=root/'source';target=root/'target';source.mkdir();target.mkdir()
            (source/'native.dll').write_bytes(b'pinned');(target/'native.dll').write_bytes(b'local-change')
            with self.assertRaises(RuntimeError):merge_tree(source,target)
            self.assertEqual((target/'native.dll').read_bytes(),b'local-change')
