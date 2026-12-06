import threading
import unittest
from unittest.mock import Mock

from agentdesktops.broker import Broker, Job
from agentdesktops.server import session_arguments


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.broker = Broker.__new__(Broker)
        self.broker.jobs = {}
        self.broker.store_lock = threading.RLock()
        self.secret = b'unit-session-key'

    def args(self, thread, operation='observe', **extra):
        return session_arguments({'operation': operation, '_session': {'threadId': thread, 'workKey': 'same-work'}, **extra}, self.broker, self.secret)

    def test_chat_binding_is_stable_and_separates_chats(self):
        self.assertEqual(self.args('one')['activity'], self.args('one')['activity'])
        self.assertNotEqual(self.args('one')['activity'], self.args('two')['activity'])

    def test_reconnect_returns_only_own_lease_after_observation(self):
        activity = self.args('one')['activity']
        job = Job(activity, 'Work', 'desktop-a')
        self.broker.jobs[activity] = job
        self.assertEqual(self.args('one')['lease'], job.lease)
        self.assertNotIn('lease', self.args('two'))
        with self.assertRaises(RuntimeError):
            self.args('one', 'type', text='unobserved')

    def test_old_lease_is_not_replaced_after_job_recreation(self):
        activity = self.args('one')['activity']
        self.broker.jobs[activity] = Job(activity, 'New work', 'desktop-a')
        arguments = self.args('one', 'type', text='stale', lease='old-lease')
        self.assertEqual(arguments['lease'], 'old-lease')
        with self.assertRaises(RuntimeError):
            self.broker.dispatch(arguments)


if __name__ == '__main__':
    unittest.main()
