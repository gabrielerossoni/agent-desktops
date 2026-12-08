import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from agentdesktops.broker import Broker, Job


class PointerStyleTests(unittest.TestCase):
    def setup_engine(self, base, focus='compatibility'):
        broker=Broker.__new__(Broker)
        broker.executable=base/'engine.exe';broker.executable.touch()
        broker.runtime=base/'native';broker.runtime.mkdir()
        (broker.runtime/'ProtoInputLoader64.dll').touch()
        broker.accessor=base/'accessor.dll'
        engine=Mock();broker.engine_factory=Mock(return_value=engine)
        job=Job('pointer-test','Pointer preview','owned-desktop')
        job.selected=123;job.owned_windows={123:77};job.processes={77:'process-token'}
        job.application_focus=focus
        return broker,job,engine

    def test_native_pointer_is_applied_once_without_changing_keyboard_policy(self):
        for focus in ('compatibility','native_controls'):
            with self.subTest(focus=focus), tempfile.TemporaryDirectory() as temporary:
                broker,job,engine=self.setup_engine(Path(temporary),focus)
                self.assertIs(broker.ensure_engine(job),engine)
                calls=engine.tool.call_args_list
                self.assertEqual([call.args[0] for call in calls],['routing_start','routing_settings'])
                settings=calls[1].args[1]['settings']
                self.assertEqual(settings['keyboard'],calls[0].args[1]['initial_keyboard'][0])
                self.assertEqual(settings['keyboard']['application_focus'],focus)
                self.assertEqual(settings['shape'],'system')
                self.assertFalse(settings['follow_application'])
                self.assertFalse(settings['label'])
                self.assertEqual(settings['color'],[22,139,255])
                broker.ensure_engine(job)
                self.assertEqual(engine.tool.call_count,2)

    def test_failed_pointer_setup_closes_unpublished_engine(self):
        with tempfile.TemporaryDirectory() as temporary:
            broker,job,engine=self.setup_engine(Path(temporary))
            engine.tool.side_effect=[{},RuntimeError('style rejected')]
            with self.assertRaisesRegex(RuntimeError,'style rejected'):broker.ensure_engine(job)
            engine.close.assert_called_once()
            self.assertIsNone(job.engine)
