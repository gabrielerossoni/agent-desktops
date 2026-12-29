"""Owned-target acceptance. Run in the real interactive Windows session."""
import base64
import ctypes as C
from ctypes import wintypes as W
import json
from pathlib import Path
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
import threading
import os

from agentdesktops.broker import Broker, ROOT
from agentdesktops import native
from agentdesktops.tests.mouse_observer import MouseObserver


def main(runtime=ROOT):
    receipt = {"checks": [], "error": None}
    visits = os.environ.get('AGENTDESKTOPS_TEST_VISIT_DESKTOPS') == '1'
    broker = Broker(root=runtime, indicators=True, data_dir=ROOT / "data/agentdesktops/acceptance/runs" / uuid.uuid4().hex,
                    allow_navigation=visits)
    created = []
    before = broker.desktops.inspect()
    foreground = int(native.USER.GetForegroundWindow() or 0)
    cursor = W.POINT()
    native.USER.GetCursorPos(C.byref(cursor))
    initial_cursor = (cursor.x, cursor.y)
    mouse = MouseObserver()
    name = "acceptance-" + uuid.uuid4().hex[:8]
    evidence = ROOT / "data/agentdesktops/acceptance"
    evidence.mkdir(parents=True, exist_ok=True)
    try:
        for index in range(2):
            activity = name + "-" + str(index)
            report = evidence / (activity + ".json")
            result = broker.dispatch({"operation": "launch", "activity": activity,
                "label": "Collaudo " + str(index + 1), "executable": str(broker.executable),
                "arguments": ["probe", "--automation", "--native-controls-fixture",
                              "--accelerator-fixture", "--report", str(report)]})
            job = broker.jobs[activity]
            created.append(job)
            receipt["checks"].append({"launch": result})
            command = {"activity": activity, "lease": job.lease}
            result = broker.dispatch({**command, "operation": "observe"})
            images = [item for item in result["capture"]["content"] if item["type"] == "image"]
            assert images, "The inactive desktop did not produce an image"
            image = base64.b64decode(images[0]["data"])
            bounds = native.client_bounds(job.selected)
            assert int.from_bytes(image[16:20], "big") == bounds["width"], "Screenshot/input DPI width mismatch"
            assert int.from_bytes(image[20:24], "big") == bounds["height"], "Screenshot/input DPI height mismatch"
            (evidence / (activity + ".png")).write_bytes(image)
            receipt["checks"].append({"inactive_capture": activity})
            broker.dispatch({**command, "operation": "click", "x": 260, "y": 70})
            marker = "JOB" + str(index)
            broker.dispatch({**command, "operation": "type", "text": marker})
            deadline = time.monotonic() + 8
            while True:
                time.sleep(0.1)
                try:
                    snapshot = json.loads(report.read_text(encoding="utf-8"))
                except json.JSONDecodeError:
                    if time.monotonic() >= deadline:
                        raise
                    continue
                texts = snapshot["keyboard_focus_fixture"]["edit_text"]
                if marker in texts[1] or time.monotonic() >= deadline:
                    break
            assert marker in texts[1], ("Virtual click/text did not reach the second editor", texts)
            assert snapshot["mouse_event_count"] > 0, "Mouse input never reached the application"
            assert "JOB" + str(1 - index) not in " ".join(texts), "Cross-job input"
            receipt["checks"].append({"virtual_text": marker, "texts": texts})
            broker.dispatch({**command, "operation": "pause"})
            try:
                broker.dispatch({**command, "operation": "type", "text": "MUST_NOT_APPEAR"})
                raise AssertionError("Paused input was accepted")
            except RuntimeError as error:
                assert "paused" in str(error)
            broker.dispatch({**command, "operation": "observe"})
            broker.dispatch({**command, "operation": "resume"})
            receipt["checks"].append({"pause_resume": activity})
        receipt["foreground_unchanged"] = foreground == int(native.USER.GetForegroundWindow() or 0)
        native.USER.GetCursorPos(C.byref(cursor))
        receipt["physical_cursor_unchanged"] = initial_cursor == (cursor.x, cursor.y)
        receipt["current_desktop_unchanged"] = before["current"] == broker.desktops.inspect()["current"]
        receipt["injected_mouse_moves"] = mouse.injected
        receipt["physical_mouse_moves"] = mouse.physical
        receipt["physical_key_presses"] = mouse.keyboard_physical
        receipt["injected_key_presses"] = mouse.keyboard_injected
        receipt["concurrent_user_input_observed"] = bool(mouse.physical or mouse.keyboard_physical)
        if not receipt["concurrent_user_input_observed"]:
            assert receipt["foreground_unchanged"], "Foreground changed while the user was idle"
            assert receipt["current_desktop_unchanged"], "The test switched the idle user's desktop"
        assert mouse.injected == 0, "An injected movement reached the physical mouse stream"
        assert mouse.keyboard_injected == 0, "An injected key reached the global keyboard stream"
        original = before["desktops"][before["current"]]["id"]
        barrier = threading.Barrier(2)

        def continue_work(job, index):
            command = {"activity": job.activity, "lease": job.lease}
            barrier.wait(timeout=5)
            for step in range(5):
                broker.dispatch({**command, "operation": "type", "text": str(step)})
                time.sleep(0.1)
            return job.state

        visited = []
        try:
            with ThreadPoolExecutor(max_workers=2) as pool:
                futures = [pool.submit(continue_work, job, i) for i, job in enumerate(created)]
                while not all(future.done() for future in futures):
                    if visits:
                        for job in created:
                            assert broker.desktops.dll.GoToDesktopNumber(broker.desktops.number(job.desktop)) >= 0
                            visited.append(job.desktop)
                            time.sleep(0.15)
                    else:
                        time.sleep(.1)
                assert all(future.result() == "running" for future in futures)
        finally:
            if visits:
                broker.desktops.dll.GoToDesktopNumber(broker.desktops.number(original))
        if visits:
            assert len(set(visited)) == 2, "Both running agent desktops must be visited"
        receipt["observation_switches"] = len(visited)
        receipt['background_only'] = not visits
        if not visits:
            assert broker.desktops.navigation_calls == 0
        for index, job in enumerate(created):
            report = evidence / (job.activity + ".json")
            deadline = time.monotonic() + 5
            while True:
                try:
                    texts = json.loads(report.read_text())["keyboard_focus_fixture"]["edit_text"]
                    if texts[1] == "JOB" + str(index) + "01234":
                        break
                except json.JSONDecodeError:
                    pass
                if time.monotonic() >= deadline:
                    raise AssertionError(("Concurrent text/desktop switching failed", index, texts))
                time.sleep(0.1)
            receipt["checks"].append({"concurrent_observation": job.activity, "texts": texts})
        receipt["injected_mouse_moves_after_observation"] = mouse.injected
        assert mouse.injected == 0
        receipt["passed"] = True
    except Exception as error:
        receipt["passed"] = False
        receipt["error"] = repr(error)
        raise
    finally:
        phases=[]
        for job in created:
            try:
                broker.dispatch({"operation": "release", "activity": job.activity, "lease": job.lease})
                phases.append({'phase':'release','injected_keys':mouse.keyboard_injected,'injected_mouse':mouse.injected})
            except Exception as error:
                receipt["checks"].append({"cleanup_error": str(error)})
            for hwnd in list(job.owned_windows):
                try:
                    job.require_target(broker.desktops, hwnd)
                    native.USER.PostMessageW(hwnd, 0x10, 0, 0)
                except Exception:
                    pass
            time.sleep(0.4)
            phases.append({'phase':'close_test_app','injected_keys':mouse.keyboard_injected,'injected_mouse':mouse.injected})
            try:
                broker.desktops.remove_if_empty(job.desktop)
                phases.append({'phase':'remove_empty_desktop','injected_keys':mouse.keyboard_injected,'injected_mouse':mouse.injected})
            except RuntimeError:
                pass
        mouse.close()
        receipt['cleanup_input_counts']=phases
        if mouse.injected or mouse.keyboard_injected:
            receipt['passed']=False
            receipt['error']='Injected global input observed; inspect phase counts'
        (evidence / "latest.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
        print(json.dumps({key:value for key,value in receipt.items() if key!='checks'}, indent=2))
        if receipt.get('passed') is False and receipt.get('error')=='Injected global input observed; inspect phase counts':
            raise AssertionError(receipt['error'])


if __name__ == "__main__":
    main()
