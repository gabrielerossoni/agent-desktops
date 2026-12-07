import threading
import unittest
from unittest.mock import Mock
from agentdesktops.broker import Broker,Job


class SessionBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.broker=Broker.__new__(Broker);self.job=Job('owned','Owned','desktop')
        self.broker.jobs={'owned':self.job};self.broker.store_lock=threading.RLock()
        self.broker.session_status=Mock(return_value={'interactive':False,'reason':'unavailable'})
        self.broker.save=Mock();self.broker.policy=Mock();self.broker.acquire=Mock();self.broker.select=Mock()

    def test_locked_session_blocks_launch_before_creating_a_desktop(self):
        with self.assertRaisesRegex(RuntimeError,'session|desktop'):
            self.broker.dispatch({'operation':'launch','activity':'new','executable':'app.exe'})
        self.broker.acquire.assert_not_called()

    def test_locked_observation_pauses_and_returns_no_screen_or_tree(self):
        result=self.broker.dispatch({'operation':'observe','activity':'owned','lease':self.job.lease})
        self.assertEqual(self.job.state,'paused');self.assertFalse(result['session']['interactive'])
        self.assertEqual(result['screenshots'],[]);self.assertIsNone(result['accessibility']);self.broker.select.assert_not_called()

    def test_unlock_does_not_silently_resume_a_paused_job(self):
        self.broker.dispatch({'operation':'observe','activity':'owned','lease':self.job.lease})
        self.broker.session_status.return_value={'interactive':True}
        with self.assertRaisesRegex(RuntimeError,'paused'):
            self.broker.dispatch({'operation':'type','activity':'owned','lease':self.job.lease,'text':'must not run'})
        self.broker.select.assert_not_called()
