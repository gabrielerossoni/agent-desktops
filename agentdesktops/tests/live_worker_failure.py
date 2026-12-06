"""A dead input worker must pause the job and preserve its application."""
import json
import time
import uuid

from agentdesktops import native
from agentdesktops.broker import Broker, ROOT
from agentdesktops.tests.mouse_observer import MouseObserver


def main():
    broker = Broker(data_dir=ROOT / "data/agentdesktops/acceptance/runs" / uuid.uuid4().hex)
    activity = "acceptance-worker-" + uuid.uuid4().hex[:8]
    job = None
    observer = MouseObserver()
    receipt = {"passed": False}
    try:
        broker.dispatch({"operation": "launch", "activity": activity, "label": "Collaudo perdita motore",
            "executable": str(broker.executable), "arguments": ["probe", "--automation", "--native-controls-fixture",
            "--report", str(broker.data / "native-report.json")]})
        job = broker.jobs[activity]
        command = {"activity": activity, "lease": job.lease}
        broker.dispatch({**command, "operation": "observe"})
        hwnd = job.selected
        broker.dispatch({**command, 'operation':'type','text':'Prima'})
        job.engine.tool('routing_input', {'action':'button','user':0,'button':'primary','pressed':True})
        job.engine.tool('routing_input', {'action':'key','user':0,'key':'a','pressed':True})
        time.sleep(.15)
        job.engine.process.kill()
        job.engine.process.wait(timeout=5)
        try:
            broker.dispatch({**command, "operation": "type", "text": "MUST_NOT_APPEAR"})
            raise AssertionError("A dead worker accepted input")
        except RuntimeError:
            pass
        assert job.state == "paused" and native.USER.IsWindow(hwnd)
        broker.dispatch({**command,'operation':'observe'})
        try:
            broker.dispatch({**command,'operation':'resume'})
            raise AssertionError('An uncommitted attachment was reused')
        except RuntimeError as error:
            assert 'restart' in str(error).lower(),str(error)
        time.sleep(.2)
        report=json.loads((broker.data/'native-report.json').read_text())
        assert 'Prima' in report['text'] and 'MUST_NOT_APPEAR' not in report['text'],report['text']
        assert observer.injected == observer.keyboard_injected == 0
        broker.dispatch({**command, "operation": "release"})
        assert native.USER.IsWindow(hwnd)
        receipt.update(passed=True, paused_on_worker_exit=True, app_preserved=True, global_injected_input=0,
                       scope="Worker exit during attached input with held key and mouse button", quarantined=True,
                       read_only_capture=True, recovery='Save preserved documents, release and restart the affected app')
    finally:
        observer.close()
        if job:
            if activity in broker.jobs:
                broker.dispatch({"operation": "release", "activity": activity, "lease": job.lease})
            for hwnd in list(job.owned_windows):
                if native.USER.IsWindow(hwnd):
                    native.USER.PostMessageW(hwnd, 0x10, 0, 0)
            time.sleep(.2)
            try:
                broker.desktops.remove_if_empty(job.desktop)
            except RuntimeError:
                pass
        (ROOT / "data/agentdesktops/acceptance/worker-failure.json").write_text(json.dumps(receipt, indent=2))
        print(json.dumps(receipt))


if __name__ == "__main__":
    main()
