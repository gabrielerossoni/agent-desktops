"""Detect the reported startup flash with an app that forces itself visible."""
import ctypes as C
from ctypes import wintypes as W
import json
import threading
import time
import uuid

from agentdesktops import native
from agentdesktops.broker import Broker, ROOT

native.signature(native.USER, "GetDC", W.HDC, W.HWND)
native.signature(native.USER, "ReleaseDC", C.c_int, W.HWND, W.HDC)
native.signature(native.GDI, "GetPixel", W.DWORD, W.HDC, C.c_int, C.c_int)


def main():
    receipts = []
    for bits in ("64", "32"):
        run = uuid.uuid4().hex
        broker = Broker(data_dir=ROOT / "data/agentdesktops/acceptance/runs" / run)
        original = broker.desktops.inspect()
        original_id = original["desktops"][original["current"]]["id"]
        activity = "acceptance-visibility-" + run[:8]
        label = "Verifica avvio invisibile " + bits + " bit"
        report_path = broker.data / "visibility.json"
        stop = threading.Event()
        samples = []
        target_color = 19 | (209 << 8) | (71 << 16)
        job = None

        def watch():
            dc = native.USER.GetDC(None)
            try:
                while not stop.is_set():
                    samples.append(native.GDI.GetPixel(dc, 200, 200) == target_color)
                    stop.wait(0.01)
            finally:
                native.USER.ReleaseDC(None, dc)

        watcher = threading.Thread(target=watch)
        watcher.start()
        try:
            result = broker.dispatch({"operation": "launch", "activity": activity, "label": label,
                "executable": str(ROOT / ("runtime/guards" if (ROOT/'release-layout.json').exists()
                                           else "bin/agentdesktops") / ("visibility-probe" + bits + ".exe")),
                "arguments": [str(report_path), '--audio-test']})
            job = broker.jobs[activity]
            time.sleep(0.8)
            status = json.loads(report_path.read_text())
            current = broker.desktops.inspect()
            title = next(item["name"] for item in current["desktops"] if item["id"] == job.desktop)
            before_show = native.USER.GetPropW(job.selected, "AgentDesktops.Guard.BeforeShow")
            helpers = [window for window in native.windows(job.processes, True)
                       if window["title"] == "AgentDesktops hidden helper"]
            assert len(helpers) == 1 and not native.USER.IsWindowVisible(helpers[0]["hwnd"]), "A hidden helper was exposed"
            assert helpers[0]["hwnd"] not in job.owned_windows
            assert before_show, "The visibility guard did not precede the first show message"
            assert title == label, title
            assert current["desktops"][current["current"]]["id"] == original_id, "Startup switched the user's desktop"
            assert samples and not any(samples), "Missing samples or visible startup flash"
            assert status["foreground_acquired_before_assignment"] == 0, status
            assert status['suppressed_sounds']>=2,status
            receipts.append({"bits": bits, "passed": True, "desktop_name": title,
                "sampled_frames": len(samples), "exposed_frames": sum(samples), "guard_before_show": True,
                "foreground_acquired_before_assignment": status["foreground_acquired_before_assignment"],
                "hidden_helper_preserved": True})
            receipts[-1]['notification_sounds_suppressed']=status['suppressed_sounds']
        finally:
            stop.set()
            watcher.join(3)
            if job:
                broker.dispatch({"operation": "release", "activity": activity, "lease": job.lease})
                for hwnd in list(job.owned_windows):
                    if native.USER.IsWindow(hwnd):
                        native.USER.PostMessageW(hwnd, 0x10, 0, 0)
                time.sleep(0.3)
                broker.desktops.remove_if_empty(job.desktop)
    (ROOT / "data/agentdesktops/acceptance/visibility.json").write_text(json.dumps(receipts, indent=2), encoding="utf-8")
    print(json.dumps(receipts))


if __name__ == "__main__":
    main()
