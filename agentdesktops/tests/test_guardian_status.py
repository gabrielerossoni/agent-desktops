import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock,patch
from agentdesktops.guardian import Guardian
from agentdesktops.state_io import atomic


class GuardianStatusTests(unittest.TestCase):
    def test_unchanged_status_is_reused_but_host_and_new_errors_are_checked(self):
        with tempfile.TemporaryDirectory() as folder:
            directory=Path(folder);status=directory/'status.json'
            atomic(status,json.dumps({'guards':[]}))
            tree=Guardian.__new__(Guardian);tree.directory=directory;tree.seen=set();tree.host_ref=Mock();tree.host_ref.poll.return_value=None
            original=Path.read_text;reads=[]
            def counted(path,*args,**kwargs):
                if path==status:reads.append(1)
                return original(path,*args,**kwargs)
            with patch.object(Path,'read_text',counted):
                for _ in range(3):self.assertEqual(tree.drain(),[])
                self.assertEqual(len(reads),1)
                self.assertEqual(tree.host_ref.poll.call_count,3)
                atomic(status,json.dumps({'guards':[],'error':'new guardian failure'}))
                tree.drain();self.assertEqual(tree.error,'new guardian failure');self.assertEqual(len(reads),2)
