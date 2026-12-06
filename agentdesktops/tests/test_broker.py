import unittest
import threading
from unittest.mock import Mock, patch

from agentdesktops.broker import Broker, Job, validate_activity, validate_label, validate_point


class OwnershipTests(unittest.TestCase):
    def test_release_remains_available_after_guardian_failure(self):
        broker=Broker.__new__(Broker);job=Job('failed-guardian','Work','desktop-a')
        broker.jobs={job.activity:job};broker.store_lock=threading.RLock()
        broker.refresh=Mock(side_effect=RuntimeError('guardian exited'))
        broker.save=Mock();broker.desktops=Mock();broker.desktops.remove_if_empty.return_value=False
        broker.retired=Mock()
        broker.retired.collect.return_value=[]
        tree=Mock();job.process_trees=[tree]
        engine=Mock();job.engine=engine
        result=broker.dispatch({'operation':'release','activity':job.activity,'lease':job.lease})
        self.assertEqual(result['applications'],'preserved');self.assertNotIn(job.activity,broker.jobs)
        tree.close.assert_called_once();engine.close.assert_called_once()

    def test_activity_is_bounded_and_cannot_be_a_path(self):
        self.assertEqual(validate_activity("chat-123"), "chat-123")
        for value in ("", "../private", "x" * 101, "a\nb"):
            with self.assertRaises(ValueError):
                validate_activity(value)

    def test_desktop_name_is_the_work_title(self):
        self.assertEqual(validate_label("  Controllo   fatture\nfornitori  "), "Controllo fatture fornitori")
        for value in (None, "", "  ", 123, "Titolo\0nascosto"):
            with self.assertRaises(ValueError):
                validate_label(value)
        broker = Broker.__new__(Broker)
        broker.jobs, broker.indicators = {}, False
        broker.accepting = True
        broker.store_lock = threading.RLock()
        broker.desktops, broker.save = Mock(), Mock()
        broker.desktops.create.return_value = "desktop-a"
        broker.acquire("chat-123", "Controllo fatture", None)
        broker.desktops.create.assert_called_once_with("Controllo fatture")

    def test_idle_maintenance_closes_acquisition_atomically(self):
        broker=Broker.__new__(Broker);broker.store_lock=threading.RLock()
        broker.jobs={'active':object()};broker.accepting=True
        with self.assertRaisesRegex(RuntimeError,'jobs exist'):broker.stop_if_idle()
        self.assertTrue(broker.accepting)
        broker.jobs.clear();broker.stop_if_idle()
        with self.assertRaisesRegex(RuntimeError,'maintenance'):broker.acquire('new','Work',None)

    def test_points_must_be_inside_current_capture(self):
        self.assertEqual(validate_point(0, 0, {"width": 30, "height": 20}), (0, 0))
        for x, y in ((-1, 0), (30, 0), (0, 20), (True, 1)):
            with self.assertRaises(ValueError):
                validate_point(x, y, {"width": 30, "height": 20})

    def test_stale_lease_is_rejected(self):
        job = Job("chat-123", "Work", "desktop-a")
        with self.assertRaises(RuntimeError):
            job.require_lease("an-old-lease")
        job.require_lease(job.lease)

    def test_paused_job_rejects_input_before_engine_call(self):
        job = Job("chat-123", "Work", "desktop-a")
        job.state = "paused"
        job.engine = Mock()
        with self.assertRaises(RuntimeError):
            job.require_active()
        job.engine.tool.assert_not_called()

    def test_unowned_window_never_reaches_desktop_api(self):
        job = Job("chat-123", "Work", "desktop-a")
        desktop = Mock()
        with self.assertRaises(RuntimeError):
            job.require_target(desktop, 999)
        desktop.require_window.assert_not_called()

    def test_assigned_identity_is_rechecked(self):
        job = Job("chat-123", "Work", "desktop-a")
        job.processes[10] = "token"
        job.owned_windows[100] = 10
        desktop = Mock()
        desktop.require_window.side_effect = RuntimeError("outside desktop")
        with self.assertRaises(RuntimeError):
            job.require_target(desktop, 100)
        desktop.require_window.assert_called_once_with(100, 10, "token", "desktop-a")

    def test_paused_observation_keeps_the_selected_target(self):
        job = Job("chat-123", "Work", "desktop-a")
        job.state, job.selected, job.engine_selected = "paused", 100, 100
        job.processes, job.owned_windows = {10: "token"}, {100: 10}
        broker = Broker.__new__(Broker)
        broker.desktops = Mock()
        broker.refresh = Mock()
        engine = Mock()
        broker.ensure_engine = Mock(return_value=engine)
        self.assertEqual(broker.select(job, None), (engine, 100))
        engine.tool.assert_not_called()

    def test_public_listing_does_not_disclose_control_leases(self):
        broker = Broker.__new__(Broker)
        broker.jobs = {"chat-123": Job("chat-123", "Work", "desktop-a")}
        broker.store_lock = threading.RLock()
        broker.desktops = Mock()
        result = broker.dispatch({"operation": "list"})
        self.assertNotIn("lease", result["jobs"][0])

    def test_queued_requests_cannot_act_after_release_and_reacquire(self):
        for operation in ("type", "release", "launch"):
            with self.subTest(operation=operation):
                broker = Broker.__new__(Broker)
                broker.store_lock = threading.RLock()
                old = Job("chat-123", "Old work", "desktop-a")
                replacement = Job("chat-123", "New work", "desktop-b")
                broker.jobs = {old.activity: old}
                broker._perform = Mock()
                broker.acquire = Mock(return_value=old)
                waiting = threading.Event()
                lock = threading.Lock()
                lock.acquire()

                class HeldLock:
                    def __enter__(self):
                        waiting.set()
                        lock.acquire()
                    def __exit__(self, *_):
                        lock.release()

                old.lock = HeldLock()
                failures = []

                def queued():
                    try:
                        broker.dispatch({"operation": operation, "activity": old.activity, "lease": old.lease})
                    except RuntimeError as error:
                        failures.append(str(error))

                thread = threading.Thread(target=queued)
                thread.start()
                self.assertTrue(waiting.wait(2))
                old.state = "released"
                broker.jobs[old.activity] = replacement
                lock.release()
                thread.join(2)
                self.assertFalse(thread.is_alive())
                self.assertEqual(len(failures), 1)
                broker._perform.assert_not_called()
                self.assertIs(broker.jobs[old.activity], replacement)


if __name__ == "__main__":
    unittest.main()
