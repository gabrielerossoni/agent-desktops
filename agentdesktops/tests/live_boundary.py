"""Reject a moved application and a closed HWND before delivering more input."""
import json
import time
import uuid

from agentdesktops import native
from agentdesktops.broker import Broker, ROOT
from agentdesktops.tests.mouse_observer import MouseObserver


def main():
    broker = Broker(data_dir=ROOT / "data/agentdesktops/acceptance/runs" / uuid.uuid4().hex)
    activity = "acceptance-boundary-" + uuid.uuid4().hex[:8]
    other = broker.desktops.create("Collaudo confine finestre")
    report = broker.data / "native-report.json"
    job = None
    observer = MouseObserver()
    receipt = {"passed": False}
    try:
        broker.dispatch({"operation": "launch", "activity": activity, "label": "Collaudo isolamento finestre",
            "executable": str(broker.executable), "arguments": ["probe", "--automation", "--native-controls-fixture",
            "--report", str(report)]})
        job = broker.jobs[activity]
        command = {"activity": activity, "lease": job.lease}
        broker.dispatch({**command, "operation": "click", "x": 260, "y": 70})
        broker.dispatch({**command, "operation": "type", "text": "BEFORE"})
        hwnd = job.selected
        broker.desktops.move(hwnd, other)
        try:
            broker.dispatch({**command, "operation": "type", "text": "MUST_NOT_APPEAR"})
            raise AssertionError("Input outside the assigned desktop was accepted")
        except RuntimeError as error:
            assert "outside" in str(error)
        assert job.state == "paused"
        texts = json.loads(report.read_text())["keyboard_focus_fixture"]["edit_text"]
        assert texts[1] == "BEFORE", texts
        broker.desktops.move(hwnd, job.desktop)
        broker.dispatch({**command, "operation": "observe"})
        broker.dispatch({**command, "operation": "resume"})
        native.USER.PostMessageW(hwnd, 0x10, 0, 0)
        deadline = time.monotonic() + 4
        while native.USER.IsWindow(hwnd) and time.monotonic() < deadline:
            time.sleep(.05)
        assert not native.USER.IsWindow(hwnd)
        try:
            broker.dispatch({**command, "operation": "click", "window": hwnd, "x": 20, "y": 20})
            raise AssertionError("A closed window was accepted")
        except RuntimeError:
            pass
        assert job.state == "paused"
        assert observer.injected == observer.keyboard_injected == 0
        receipt.update(passed=True, moved_window_rejected=True, closed_window_rejected=True,
                       no_extra_text=True, global_injected_input=0)
    finally:
        observer.close()
        job = job or broker.jobs.get(activity)
        if job:
            try:
                broker.dispatch({"operation": "release", "activity": activity, "lease": job.lease})
            finally:
                for window in native.windows(job.processes,True):
                    if window['class_name']=='ProtoInputMultiPlex.AutomationProbe':
                        native.require_identity(window['pid'],job.processes[window['pid']])
                        native.USER.PostMessageW(window['hwnd'], 0x10, 0, 0)
        broker.close()
        time.sleep(.2)
        for desktop in (other, job.desktop if job else None):
            if desktop:
                try:
                    broker.desktops.remove_if_empty(desktop)
                except RuntimeError:
                    pass
        (ROOT / "data/agentdesktops/acceptance/boundary.json").write_text(json.dumps(receipt, indent=2))
        print(json.dumps(receipt))


if __name__ == "__main__":
    main()
