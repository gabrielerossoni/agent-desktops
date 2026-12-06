"""Retain an application across broker shutdown and restore guarded virtual input."""
import json
import time
import uuid

from agentdesktops import native
from agentdesktops.broker import Broker, ROOT


def main():
    data = ROOT / "data/agentdesktops/acceptance/runs" / uuid.uuid4().hex
    broker = Broker(data_dir=data)
    activity = "acceptance-recovery-" + uuid.uuid4().hex[:8]
    report = data / "native-report.json"
    job = None
    receipt = {"passed": False}
    try:
        broker.dispatch({"operation": "launch", "activity": activity, "label": "Verifica ripresa del lavoro",
            "executable": str(broker.executable), "arguments": ["probe", "--automation", "--native-controls-fixture",
            "--report", str(report)]})
        job = broker.jobs[activity]
        command = {"activity": activity, "lease": job.lease}
        broker.dispatch({**command, "operation": "click", "x": 260, "y": 70})
        broker.dispatch({**command, "operation": "type", "text": "Prima"})
        desktop, lease, hwnd = job.desktop, job.lease, job.selected
        broker.close()
        assert native.USER.IsWindow(hwnd), "Shutdown closed the application"
        broker = Broker(data_dir=data)
        job = broker.jobs[activity]
        assert job.state == "paused" and job.desktop == desktop and job.lease == lease
        broker.dispatch({**command, "operation": "observe"})
        assert job.state == "paused", "Observation resumed input"
        broker.dispatch({**command, "operation": "resume"})
        assert job.launch_guards and job.indicator
        broker.dispatch({**command, "operation": "click", "x": 260, "y": 70})
        broker.dispatch({**command, "operation": "type", "text": "Dopo"})
        receipt["after_resume"] = job.engine.tool("routing_state")
        deadline = time.monotonic() + 5
        while True:
            time.sleep(.1)
            texts = json.loads(report.read_text())["keyboard_focus_fixture"]["edit_text"]
            if texts[1] == "PrimaDopo":
                break
            if time.monotonic() >= deadline:
                raise AssertionError(texts)
        # Exercise the actual native button's notification path, without global input.
        native.USER.SendMessageW(job.indicator.button, 0xF5, 0, 0)
        deadline = time.monotonic() + 3
        while job.state != "paused" and time.monotonic() < deadline:
            time.sleep(.03)
        assert job.state == "paused", "The Pause button did not pause its job"
        receipt.update(passed=True, retained_window=True, retained_desktop=True,
                       observation_kept_paused=True, guards_restored=True, native_pause_button=True, text=texts[1])
    except Exception as error:
        receipt["error"] = repr(error)
        raise
    finally:
        if job:
            try:
                broker.dispatch({"operation": "release", "activity": activity, "lease": job.lease})
            except Exception as error:
                receipt["cleanup_error"] = str(error)
            for hwnd in list(job.owned_windows):
                if native.USER.IsWindow(hwnd):
                    native.USER.PostMessageW(hwnd, 0x10, 0, 0)
            time.sleep(.3)
            broker.desktops.remove_if_empty(job.desktop)
        (ROOT / "data/agentdesktops/acceptance/recovery.json").write_text(json.dumps(receipt, indent=2))
        print(json.dumps({key: value for key, value in receipt.items() if key != "after_resume"}))


if __name__ == "__main__":
    main()
