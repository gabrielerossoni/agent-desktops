import tempfile
import unittest
from unittest.mock import Mock,patch
from agentdesktops.retired import RetiredDesktops
from agentdesktops.broker import Job


class RetiredTests(unittest.TestCase):
    def test_live_app_is_preserved_then_closed_desktop_is_removed_after_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            desktops=Mock();desktops.inspect.return_value={'current':0,'desktops':[{'id':'ours','name':'Work','number':1}]}
            job=Job('activity','Work','ours');job.processes={123:'old-token'}
            retired=RetiredDesktops(folder,desktops);retired.retain(job)
            with patch('agentdesktops.retired.native.require_identity'):retired.collect()
            desktops.remove_if_empty.assert_not_called()
            retired=RetiredDesktops(folder,desktops)
            with patch('agentdesktops.retired.native.require_identity',side_effect=RuntimeError('exited')):retired.collect()
            desktops.remove_if_empty.assert_called_once_with('ours');self.assertEqual(retired.records,{})

    def test_current_active_renamed_and_unowned_desktops_are_preserved(self):
        for current,name,active in [(1,'Work',()),(0,'Work',('ours',)),(0,'Personal',())]:
            with self.subTest(current=current,name=name,active=active),tempfile.TemporaryDirectory() as folder:
                desktops=Mock();desktops.inspect.return_value={'current':current,'desktops':[{'id':'ours','name':name,'number':1},{'id':'personal','name':'Other','number':2}]}
                retired=RetiredDesktops(folder,desktops);retired.retain(Job('activity','Work','ours'));retired.collect(active)
                desktops.remove_if_empty.assert_not_called()
