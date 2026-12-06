import io
import os
from pathlib import Path
import tempfile
import unittest
import zipfile
from scripts.build_release import archive_file


class ArchiveTests(unittest.TestCase):
    def test_artifact_bytes_do_not_depend_on_source_mtime(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'module.py';path.write_bytes(b'known source')
            def packed():
                buffer=io.BytesIO()
                with zipfile.ZipFile(buffer,'w') as archive:archive_file(archive,path,'package/module.py')
                return buffer.getvalue()
            before=packed();os.utime(path,(123456,123456));self.assertEqual(packed(),before)
