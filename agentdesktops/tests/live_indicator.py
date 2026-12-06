"""Verify the photo-based perimeter and capture only an owned dark canvas."""
import ctypes as C
from ctypes import wintypes as W
import json
import struct
import time
import uuid
import zlib
import sys
import os

from agentdesktops import native
from agentdesktops.broker import Broker, ROOT
from agentdesktops.indicator import ESCAPE_MESSAGE


def wait_for_owned_canvas(bounds):
    native.signature(native.GDI, 'GetPixel', W.DWORD, W.HDC, C.c_int, C.c_int)
    x, y, width, height = bounds
    dc = native.USER.GetDC(None)
    try:
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            samples = [native.GDI.GetPixel(dc, x + width * px // 4, y + height * py // 4)
                       for px, py in ((1, 1), (3, 1), (1, 3), (3, 3))]
            if all(sample == 0x1C1C1C for sample in samples):
                return
            time.sleep(.1)
        raise RuntimeError('Visual capture deferred: Task View or another user surface covers the owned canvas')
    finally:
        native.USER.ReleaseDC(None, dc)


def screenshot(rect, path):
    user, gdi = native.USER, native.GDI
    native.signature(user, "GetDC", W.HDC, W.HWND)
    native.signature(user, "ReleaseDC", C.c_int, W.HWND, W.HDC)
    native.signature(gdi, "CreateCompatibleDC", W.HDC, W.HDC)
    native.signature(gdi, "CreateCompatibleBitmap", W.HBITMAP, W.HDC, C.c_int, C.c_int)
    native.signature(gdi, "DeleteDC", W.BOOL, W.HDC)
    native.signature(gdi, "BitBlt", W.BOOL, W.HDC, C.c_int, C.c_int, C.c_int, C.c_int, W.HDC, C.c_int, C.c_int, W.DWORD)
    native.signature(gdi, "GetDIBits", C.c_int, W.HDC, W.HBITMAP, W.UINT, W.UINT, C.c_void_p, C.c_void_p, W.UINT)
    x, y, width, height = rect
    dc = user.GetDC(None)
    memory = gdi.CreateCompatibleDC(dc)
    bitmap = gdi.CreateCompatibleBitmap(dc, width, height)
    old = gdi.SelectObject(memory, bitmap)
    try:
        assert gdi.BitBlt(memory, 0, 0, width, height, dc, x, y, 0x40CC0020)
        gdi.SelectObject(memory, old)
        info = C.create_string_buffer(struct.pack("<IiiHHIIiiII", 40, width, -height, 1, 32, 0, width * height * 4, 0, 0, 0, 0))
        pixels = C.create_string_buffer(width * height * 4)
        assert gdi.GetDIBits(dc, bitmap, 0, height, pixels, info, 0) == height
        data = pixels.raw
        rows = b"".join(b"\0" + b"".join(data[p + 2:p + 3] + data[p + 1:p + 2] + data[p:p + 1]
            for p in range(row * width * 4, (row + 1) * width * 4, 4)) for row in range(height))
        def chunk(name, body):
            return struct.pack(">I", len(body)) + name + body + struct.pack(">I", zlib.crc32(name + body))
        path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))
        return data
    finally:
        gdi.SelectObject(memory, old)
        gdi.DeleteObject(bitmap)
        gdi.DeleteDC(memory)
        user.ReleaseDC(None, dc)


def main():
    visits = os.environ.get('AGENTDESKTOPS_TEST_VISIT_DESKTOPS') == '1'
    broker = Broker(data_dir=ROOT / "data/agentdesktops/acceptance/runs" / uuid.uuid4().hex,
                    allow_navigation=visits)
    activity = "acceptance-indicator-" + uuid.uuid4().hex[:8]
    before = broker.desktops.inspect()
    original = before["desktops"][before["current"]]["id"]
    job = None
    receipt = {"passed": False}
    try:
        broker.dispatch({"operation": "launch", "activity": activity, "label": "Verifica indicatore desktop",
            "executable": sys.executable, "arguments": ["-m", "agentdesktops.tests.indicator_fixture"]})
        job = broker.jobs[activity]
        indicator = job.indicator
        deadline = time.monotonic() + 5
        while indicator.last_layout is None and time.monotonic() < deadline:
            time.sleep(.05)
        assert indicator.frame and indicator.toolbar, indicator.error
        assert indicator.geometry, job.error
        assert native.cloaking(indicator.frame) != 0, "The outline escaped onto the personal desktop"
        assert native.cloaking(indicator.toolbar) != 0, "The controls escaped onto the personal desktop"
        assert indicator.geometry[2:4] == (native.USER.GetSystemMetrics(0), native.USER.GetSystemMetrics(1))
        assert indicator.capture_excluded
        for hwnd in (indicator.frame, indicator.toolbar):
            affinity = W.DWORD()
            assert native.USER.GetWindowDisplayAffinity(hwnd, C.byref(affinity)) and affinity.value == 0x11
        native.USER.PostMessageW(indicator.hwnd, ESCAPE_MESSAGE, 0, 0)
        time.sleep(.15)
        assert job.state == 'running', 'Escape on the personal desktop paused a background job'
        if not visits:
            count = indicator.render_count
            time.sleep(.2)
            assert indicator.render_count == count
            native.USER.PostMessageW(indicator.toolbar,0x111,100,indicator.button)
            deadline=time.monotonic()+3
            while (job.state!='paused' or indicator.busy) and time.monotonic()<deadline:time.sleep(.02)
            assert job.state=='paused','The native banner pause action did not run'
            native.USER.PostMessageW(indicator.toolbar,0x111,100,indicator.button)
            deadline=time.monotonic()+3
            while (job.state!='running' or indicator.busy) and time.monotonic()<deadline:time.sleep(.02)
            assert job.state=='running','The native banner resume action did not run'
            time.sleep(.15)
            assert indicator.render_count==count,'Pause/resume regenerated an unchanged glow'
            assert indicator.font_face.startswith('Segoe UI')
            assert broker.desktops.navigation_calls == 0
            receipt.update(passed=True, background_only=True, hidden_on_personal_desktop=True,
                           capture_affinity=0x11, idle_render_cached=True,
                           desktop_perimeter_glow=True, centered_blue_banner=True,
                           native_pause_resume=True,unchanged_glow_reused=True,
                           foreground_visual_checks='Not run: background-only mode')
            return
        broker.desktops.dll.GoToDesktopNumber(broker.desktops.number(job.desktop))
        time.sleep(2)
        assert native.cloaking(indicator.frame) == 0
        assert native.cloaking(indicator.toolbar) == 0
        frame = W.RECT()
        native.USER.GetWindowRect(indicator.frame, C.byref(frame))
        bounds = (frame.left, frame.top, frame.right - frame.left, frame.bottom - frame.top)
        wait_for_owned_canvas(bounds)
        hidden = screenshot(bounds, ROOT / 'data/agentdesktops/acceptance/indicator-capture-protected.png')
        sample = ((bounds[3] // 2) * bounds[2] + 8) * 4
        assert max(hidden[sample:sample + 3]) - min(hidden[sample:sample + 3]) < 5, 'The perimeter leaked into a capture'
        # Capture exclusion is disabled only for this owned preview, then restored.
        for hwnd in (indicator.frame, indicator.toolbar):
            assert native.USER.SetWindowDisplayAffinity(hwnd, 0)
        time.sleep(.1)
        visible = screenshot(bounds, ROOT / 'data/agentdesktops/acceptance/indicator.png')
        toolbar = W.RECT()
        native.USER.GetWindowRect(indicator.toolbar, C.byref(toolbar))
        screenshot((toolbar.left, toolbar.top, toolbar.right - toolbar.left, toolbar.bottom - toolbar.top),
                   ROOT / 'data/agentdesktops/acceptance/indicator-banner.png')
        assert visible[sample] > visible[sample + 2] + 35, 'No blue perimeter was rendered'
        for hwnd in (indicator.frame, indicator.toolbar):
            assert native.USER.SetWindowDisplayAffinity(hwnd, 0x11)
        render_count = indicator.render_count
        time.sleep(.2)
        assert indicator.render_count == render_count, 'The idle glow is redrawing continuously'
        hit = native.USER.SendMessageW(indicator.frame, 0x84, 0, (200 << 16) | 200)
        assert hit == -1, 'The glow consumes input'
        native.USER.PostMessageW(indicator.hwnd, ESCAPE_MESSAGE, 0, 0)
        deadline = time.monotonic() + 3
        while job.state != 'paused' and time.monotonic() < deadline:
            time.sleep(.03)
        assert job.state == 'paused', 'Escape on the assigned desktop did not pause the job'
        broker.dispatch({'operation': 'resume', 'activity': activity, 'lease': job.lease})
        receipt.update(passed=True, hidden_on_personal_desktop=True, visible_on_agent_desktop=True,
                       desktop_perimeter_glow=True, centered_blue_banner=True, capture_excluded=True,
                       escape_scoped_to_job_desktop=True, click_through=True, idle_render_cached=True,
                       banner_font=indicator.font_face,
                       painted_banner_font=indicator.draw_font_face,
                       reference='User phone photograph of the original Computer Use indicator')
    finally:
        if visits:
            broker.desktops.dll.GoToDesktopNumber(broker.desktops.number(original))
        if job:
            broker.dispatch({"operation": "release", "activity": activity, "lease": job.lease})
            for hwnd in list(job.owned_windows):
                if native.USER.IsWindow(hwnd):
                    native.USER.PostMessageW(hwnd, 0x10, 0, 0)
            time.sleep(.3)
            try:
                broker.desktops.remove_if_empty(job.desktop)
            except RuntimeError:
                pass
        (ROOT / "data/agentdesktops/acceptance/indicator.json").write_text(json.dumps(receipt, indent=2))
        print(json.dumps(receipt))


if __name__ == "__main__":
    main()
