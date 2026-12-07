import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from agentdesktops.state_io import atomic


class StateTests(unittest.TestCase):
    def test_deep_windows_state_path_does_not_exceed_temp_filename_limit(self):
        import os
        if os.name!='nt':self.skipTest('Windows path limit regression')
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder).resolve()
            directory=root/('d'*(230-len(str(root))-1));directory.mkdir()
            target=directory/'status.json'
            atomic(target,'complete')
            self.assertEqual(target.read_text(),'complete')
            self.assertEqual(list(directory.iterdir()),[target])

    def test_transient_reader_collision_retries_and_publishes_complete_state(self):
        import os
        replace=os.replace;attempts=[]
        def collided(source,target):
            attempts.append(1)
            if len(attempts)<3:raise PermissionError('Reader denies delete sharing')
            return replace(source,target)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'status.json';path.write_text('old')
            with patch('agentdesktops.state_io.os.replace',side_effect=collided):atomic(path,'complete new state')
            self.assertEqual(path.read_text(),'complete new state')
            self.assertEqual(len(attempts),3)
            self.assertEqual(list(Path(folder).iterdir()),[path])
