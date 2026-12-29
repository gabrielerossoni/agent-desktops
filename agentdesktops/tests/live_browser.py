"""Native input in a new, isolated browser profile. CDP is read-only verification."""
import base64
import json
import subprocess
import time
import uuid
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from agentdesktops.broker import Broker, ROOT
from agentdesktops import native
from agentdesktops.policy import grant


def main(runtime=ROOT, browser=None):
    visits = os.environ.get('AGENTDESKTOPS_TEST_VISIT_DESKTOPS') == '1'
    broker = Broker(root=runtime, data_dir=ROOT / "data/agentdesktops/acceptance/runs" / uuid.uuid4().hex,
                    allow_navigation=visits)
    (broker.data / "acceptance").mkdir(parents=True, exist_ok=True)
    activity = "acceptance-browser-" + uuid.uuid4().hex[:8]
    browser = browser or Path.home() / "AppData/Local/BraveSoftware/Brave-Browser/Application/brave.exe"
    grant(broker.data, browser)
    fixture = ROOT / "agentdesktops/tests/browser-fixture.html"
    receipt = {"passed": False}
    job = None
    try:
        result = broker.dispatch({"operation": "launch", "activity": activity, "label": "Browser di prova",
            "executable": str(browser), "arguments": ["--remote-debugging-port=0", fixture.as_uri()]})
        job = broker.jobs[activity]
        command = {"activity": activity, "lease": job.lease}
        profile = broker.data / "browser-profiles" / job.lease
        deadline = time.monotonic() + 15
        while not (profile / "DevToolsActivePort").exists():
            if time.monotonic() >= deadline:
                raise TimeoutError("Owned browser did not publish its verification port")
            time.sleep(0.1)

        def read(expression):
            output = subprocess.check_output(["node", str(ROOT / "agentdesktops/tests/cdp_read.mjs"), str(profile), expression],
                                              text=True, timeout=12, creationflags=subprocess.CREATE_NO_WINDOW)
            return json.loads(output)

        # First-run browser toolbars can resize the viewport after DOM load.
        deadline = time.monotonic() + 25
        previous = None
        while True:
            if time.monotonic() >= deadline:
                raise TimeoutError("The owned browser viewport did not settle")
            time.sleep(.45)
            captured = broker.dispatch({**command, "operation": "observe"})
            quality = captured["screenshots"][0]["quality"]
            if quality.get("flat_interior") or quality.get("uniform"):
                previous = None
                continue
            layout = read("document.readyState==='complete' && ({dpr:devicePixelRatio,w:innerWidth,h:innerHeight,rects:['editor','button','drag'].map(id=>{const r=document.getElementById(id).getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}})})")
            bounds = native.client_bounds(job.selected)
            if layout and previous == (layout,bounds):
                break
            previous = (layout,bounds)
        offset_y = bounds["height"] - layout["h"] * layout["dpr"]
        receipt.update(layout=layout, bounds=bounds, windows=result["windows"])
        receipt["cloaking"] = native.cloaking(job.selected)
        receipt["guard_properties"] = {key: int(native.USER.GetPropW(job.selected, "AgentDesktops.Guard." + key) or 0)
                                       for key in ("Cookie", "Assigned", "OldCloak")}
        image = next(item for item in captured["capture"]["content"] if item["type"] == "image")
        (broker.data / "acceptance/browser-before.png").write_bytes(base64.b64decode(image["data"]))

        def point(index):
            rect = layout["rects"][index]
            return round(rect["x"] * layout["dpr"]), round(offset_y + rect["y"] * layout["dpr"])

        x, y = point(0)
        broker.dispatch({**command, "operation": "click", "x": x, "y": y,
                         "observation_id": captured["observation_id"], "window": job.selected})
        assert read("document.activeElement.id") == "editor", "Editor did not receive focus"
        broker.dispatch({**command, "operation": "type", "text": "AgentDesktops browser OK"})
        x, y = point(1)
        broker.dispatch({**command, "operation": "click", "x": x, "y": y})
        time.sleep(0.5)
        value = read("({text:document.getElementById('editor').value, clicks:document.getElementById('count').textContent})")
        receipt["events"] = read("window.agentEvents")
        receipt["engine_state"] = job.engine.tool("routing_state")
        assert value == {"text": "AgentDesktops browser OK", "clicks": "1"}, value
        x, y = point(2)
        before = broker.desktops.inspect()
        original = before["desktops"][before["current"]]["id"]
        try:
            with ThreadPoolExecutor(max_workers=1) as pool:
                dragging = pool.submit(broker.dispatch, {**command, "operation": "drag", "x": x, "y": y,
                    "end_x": x + round(80 * layout["dpr"]), "end_y": y + round(40 * layout["dpr"])})
                if visits:
                    broker.desktops.dll.GoToDesktopNumber(broker.desktops.number(job.desktop))
                    time.sleep(.15)
                    broker.desktops.dll.GoToDesktopNumber(broker.desktops.number(original))
                dragging.result(timeout=10)
        finally:
            if visits:
                broker.desktops.dll.GoToDesktopNumber(broker.desktops.number(original))
        time.sleep(.2)
        position = read("({x:parseFloat(document.getElementById('drag').style.left),y:parseFloat(document.getElementById('drag').style.top)})")
        assert abs(position["x"] - 120) <= 2 and abs(position["y"] - 310) <= 2, position
        receipt['drag'] = position
        receipt['background_only'] = not visits
        if not visits:
            assert broker.desktops.navigation_calls == 0
        result = broker.dispatch({**command, "operation": "observe"})
        image = next(item for item in result["capture"]["content"] if item["type"] == "image")
        (broker.data / "acceptance/browser.png").write_bytes(base64.b64decode(image["data"]))
        receipt.update(passed=True, result=value, desktop=job.desktop)
    except Exception as error:
        receipt["error"] = repr(error)
        raise
    finally:
        if job:
            receipt["desktop"] = job.desktop
            try:
                broker.dispatch({**command, "operation": "release"})
            finally:
                for hwnd in list(job.owned_windows):
                    try:
                        job.require_target(broker.desktops, hwnd)
                        native.USER.PostMessageW(hwnd, 0x10, 0, 0)
                    except (OSError, RuntimeError):
                        pass
                for _ in range(10):
                    time.sleep(0.1)
                    try:
                        if broker.desktops.remove_if_empty(job.desktop):
                            break
                    except RuntimeError:
                        break
        (broker.data / "acceptance/browser.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
        (ROOT / "data/agentdesktops/acceptance/browser.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
        broker.close()
        print(json.dumps({key: receipt[key] for key in ('passed','result','drag','background_only','error') if key in receipt}))


if __name__ == "__main__":
    main()
