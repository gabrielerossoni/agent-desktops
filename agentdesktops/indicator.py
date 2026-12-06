"""Computer Use-style perimeter glow, scoped to the job's native desktop."""
import ctypes as C
from ctypes import wintypes as W
import struct
import threading

from .native import USER, KERNEL, GDI, signature
from .glow import render_glow
from .banner import BannerPainter

RESULT = C.c_ssize_t
WNDPROC = C.WINFUNCTYPE(RESULT, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
HOOKPROC = C.WINFUNCTYPE(RESULT, C.c_int, W.WPARAM, W.LPARAM)
ESCAPE_MESSAGE = 0x8001
LAYOUT_MESSAGE = 0x8002


class WNDCLASS(C.Structure):
    _fields_ = [("style", W.UINT), ("proc", WNDPROC), ("class_extra", C.c_int),
                ("window_extra", C.c_int), ("instance", W.HINSTANCE), ("icon", W.HICON),
                ("cursor", W.HANDLE), ("brush", W.HBRUSH), ("menu", W.LPCWSTR), ("name", W.LPCWSTR)]


class PAINT(C.Structure):
    _fields_ = [("dc", W.HDC), ("erase", W.BOOL), ("rect", W.RECT),
                ("restore", W.BOOL), ("update", W.BOOL), ("reserved", C.c_byte * 32)]


class MONITORINFO(C.Structure):
    _fields_ = [("size", W.DWORD), ("monitor", W.RECT), ("work", W.RECT), ("flags", W.DWORD)]


class SIZE(C.Structure):
    _fields_ = [("width", W.LONG), ("height", W.LONG)]


class BLEND(C.Structure):
    _fields_ = [("operation", C.c_ubyte), ("flags", C.c_ubyte),
                ("alpha", C.c_ubyte), ("format", C.c_ubyte)]


class DRAWITEM(C.Structure):
    _fields_ = [("type", W.UINT), ("id", W.UINT), ("item", W.UINT), ("action", W.UINT),
                ("state", W.UINT), ("window", W.HWND), ("dc", W.HDC), ("rect", W.RECT), ("data", C.c_size_t)]


class KEYBOARD(C.Structure):
    _fields_ = [("key", W.DWORD), ("scan", W.DWORD), ("flags", W.DWORD), ("time", W.DWORD), ("extra", C.c_size_t)]


signature(KERNEL, "GetModuleHandleW", W.HMODULE, W.LPCWSTR)
signature(USER, "RegisterClassW", W.ATOM, C.POINTER(WNDCLASS))
signature(USER, "UnregisterClassW", W.BOOL, W.LPCWSTR, W.HINSTANCE)
signature(USER, "CreateWindowExW", W.HWND, W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD,
          C.c_int, C.c_int, C.c_int, C.c_int, W.HWND, W.HMENU, W.HINSTANCE, C.c_void_p)
signature(USER, "DefWindowProcW", RESULT, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
signature(USER, "BeginPaint", W.HDC, W.HWND, C.POINTER(PAINT))
signature(USER, "EndPaint", W.BOOL, W.HWND, C.POINTER(PAINT))
signature(USER, "FillRect", C.c_int, W.HDC, C.POINTER(W.RECT), W.HBRUSH)
signature(USER, "DrawTextW", C.c_int, W.HDC, W.LPCWSTR, C.c_int, C.POINTER(W.RECT), W.UINT)
signature(USER, "DrawFocusRect", W.BOOL, W.HDC, C.POINTER(W.RECT))
signature(USER, "SetWindowRgn", C.c_int, W.HWND, W.HANDLE, W.BOOL)
signature(USER, "SetWindowPos", W.BOOL, W.HWND, W.HWND, C.c_int, C.c_int, C.c_int, C.c_int, W.UINT)
signature(USER, "SetTimer", C.c_size_t, W.HWND, C.c_size_t, W.UINT, C.c_void_p)
signature(USER, "KillTimer", W.BOOL, W.HWND, C.c_size_t)
signature(USER, "InvalidateRect", W.BOOL, W.HWND, C.POINTER(W.RECT), W.BOOL)
signature(USER, "DestroyWindow", W.BOOL, W.HWND)
signature(USER, "SetWindowTextW", W.BOOL, W.HWND, W.LPCWSTR)
signature(USER, "GetMessageW", W.BOOL, C.POINTER(W.MSG), W.HWND, W.UINT, W.UINT)
signature(USER, "TranslateMessage", W.BOOL, C.POINTER(W.MSG))
signature(USER, "DispatchMessageW", RESULT, C.POINTER(W.MSG))
signature(USER, "PostQuitMessage", None, C.c_int)
signature(USER, "IsIconic", W.BOOL, W.HWND)
signature(USER, "GetDpiForWindow", W.UINT, W.HWND)
signature(USER, "MonitorFromWindow", W.HANDLE, W.HWND, W.DWORD)
signature(USER, "GetMonitorInfoW", W.BOOL, W.HANDLE, C.POINTER(MONITORINFO))
signature(USER, "SendMessageW", RESULT, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
signature(USER, "SetWindowDisplayAffinity", W.BOOL, W.HWND, W.DWORD)
signature(USER, "GetWindowDisplayAffinity", W.BOOL, W.HWND, C.POINTER(W.DWORD))
signature(USER, "GetDC", W.HDC, W.HWND)
signature(USER, "ReleaseDC", C.c_int, W.HWND, W.HDC)
signature(USER, "UpdateLayeredWindow", W.BOOL, W.HWND, W.HDC, C.POINTER(W.POINT), C.POINTER(SIZE),
          W.HDC, C.POINTER(W.POINT), W.DWORD, C.POINTER(BLEND), W.DWORD)
signature(USER, "SetWindowsHookExW", W.HANDLE, C.c_int, HOOKPROC, W.HINSTANCE, W.DWORD)
signature(USER, "UnhookWindowsHookEx", W.BOOL, W.HANDLE)
signature(USER, "CallNextHookEx", RESULT, W.HANDLE, C.c_int, W.WPARAM, W.LPARAM)
signature(GDI, "CreateSolidBrush", W.HBRUSH, W.DWORD)
signature(GDI, "CreateRoundRectRgn", W.HANDLE, C.c_int, C.c_int, C.c_int, C.c_int, C.c_int, C.c_int)
signature(GDI, "DeleteObject", W.BOOL, W.HANDLE)
signature(GDI, "SelectObject", W.HANDLE, W.HDC, W.HANDLE)
signature(GDI, "SetTextColor", W.DWORD, W.HDC, W.DWORD)
signature(GDI, "SetBkMode", C.c_int, W.HDC, C.c_int)
signature(GDI, "CreateCompatibleDC", W.HDC, W.HDC)
signature(GDI, "DeleteDC", W.BOOL, W.HDC)
signature(GDI, "CreateDIBSection", W.HBITMAP, W.HDC, C.c_void_p, W.UINT, C.POINTER(C.c_void_p), W.HANDLE, W.DWORD)
signature(GDI, "CreateFontW", W.HFONT, *([C.c_int] * 5), *([W.DWORD] * 8), W.LPCWSTR)
signature(GDI, "GetTextFaceW", C.c_int, W.HDC, C.c_int, W.LPWSTR)


class Indicator:
    def __init__(self, desktops, job, toggle, pause):
        self.desktops, self.job, self.toggle, self.pause = desktops, job, toggle, pause
        self.hwnd = self.frame = self.toolbar = self.button = self.hook = self.font = None
        self.error = self.geometry = self.last_layout = self.owner = self.font_scale = None
        self.busy = False
        self.capture_excluded = False
        self.render_count = 0
        self.glow_layout=None
        self.closed=False
        self.ready = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        if not self.ready.wait(8):
            raise RuntimeError("The desktop indicator did not start")
        if self.error:
            raise RuntimeError(self.error)

    def _hide(self):
        for hwnd in (self.frame, self.toolbar):
            if hwnd and USER.IsWindow(hwnd):
                USER.ShowWindow(hwnd, 0)
        self.last_layout = None

    def _present(self, x, y, width, height, extent, banner, blur):
        key=(self.frame,x,y,width,height,extent,banner,blur)
        if self.glow_layout==key:return
        data = render_glow(width, height, extent, banner, blur)
        screen = USER.GetDC(None)
        memory = GDI.CreateCompatibleDC(screen)
        bitmap = old = None
        try:
            info = C.create_string_buffer(struct.pack('<IiiHHIIiiII', 40, width, -height, 1, 32, 0,
                                                       width * height * 4, 0, 0, 0, 0))
            bits = C.c_void_p()
            bitmap = GDI.CreateDIBSection(screen, info, 0, C.byref(bits), None, 0)
            if not bitmap:
                raise C.WinError(C.get_last_error())
            C.memmove(bits, (C.c_ubyte * len(data)).from_buffer(data), len(data))
            old = GDI.SelectObject(memory, bitmap)
            position, origin, size, blend = W.POINT(x, y), W.POINT(), SIZE(width, height), BLEND(0, 0, 255, 1)
            if not USER.UpdateLayeredWindow(self.frame, screen, C.byref(position), C.byref(size), memory,
                                            C.byref(origin), 0, C.byref(blend), 2):
                raise C.WinError(C.get_last_error())
            self.render_count += 1
            self.glow_layout=key
        finally:
            if old:
                GDI.SelectObject(memory, old)
            if bitmap:
                GDI.DeleteObject(bitmap)
            GDI.DeleteDC(memory)
            USER.ReleaseDC(None, screen)

    def _layout(self):
        hwnd = self.job.selected
        if (not hwnd or not USER.IsWindow(hwnd) or USER.IsIconic(hwnd)
                or self.desktops.window_desktop(hwnd) != self.job.desktop):
            self._hide()
            return
        if not self.frame or not USER.IsWindow(self.frame) or not USER.IsWindow(self.toolbar):
            for old in (self.toolbar, self.frame):
                if old and USER.IsWindow(old):
                    USER.DestroyWindow(old)
            instance = KERNEL.GetModuleHandleW(None)
            self.frame = USER.CreateWindowExW(0x080800A8, self.name, 'AgentDesktops perimeter', 0x80000000,
                0, 0, 1, 1, hwnd, None, instance, None)
            self.toolbar = USER.CreateWindowExW(0x08000088, self.name, 'AgentDesktops · ' + self.job.label, 0x80000000,
                0, 0, 1, 1, hwnd, None, instance, None)
            self.button = USER.CreateWindowExW(0, 'BUTTON', '', 0x5001400B,
                0, 0, 1, 1, self.toolbar, 100, instance, None)
            if not self.frame or not self.toolbar or not self.button:
                raise C.WinError(C.get_last_error())
            # Match the original indicator's capture exclusion, without changing
            # the application's capture policy or the agent's screenshots.
            self.capture_excluded = bool(USER.SetWindowDisplayAffinity(self.frame, 0x11)
                                         and USER.SetWindowDisplayAffinity(self.toolbar, 0x11))
            self.geometry = self.last_layout = None
            self.owner = hwnd
        if self.owner != hwnd:
            USER.SetWindowLongPtrW(self.frame, -8, hwnd)
            USER.SetWindowLongPtrW(self.toolbar, -8, hwnd)
            self.owner = hwnd
        monitor = MONITORINFO()
        monitor.size = C.sizeof(monitor)
        if not USER.GetMonitorInfoW(USER.MonitorFromWindow(hwnd, 2), C.byref(monitor)):
            raise C.WinError(C.get_last_error())
        rect = monitor.monitor
        scale = max(96, USER.GetDpiForWindow(hwnd)) / 96
        text=self.job.label+(' · In pausa · Riprendi' if self.job.state=='paused' else ' · Codex al lavoro · Pausa · Esc')
        layout = (rect.left, rect.top, rect.right, rect.bottom, scale, text, hwnd, self.job.state,self.busy)
        if self.last_layout == layout and USER.IsWindowVisible(self.toolbar):
            return
        self.painter.set_scale(scale)
        width, height = rect.right - rect.left, rect.bottom - rect.top
        dc = USER.GetDC(self.toolbar)
        try:measured=self.painter.measure(dc,self.job.label)
        finally:USER.ReleaseDC(self.toolbar,dc)
        self.font_face=self.painter.face
        bar_width=min(round(560*scale),max(round(320*scale),measured+round(155*scale)),width-round(32*scale))
        bar_height, radius = round(48 * scale), round(8 * scale)
        bar_x, bar_y = (width - bar_width) // 2, round(40 * scale)
        extent = round(52 * scale)
        self.geometry = (rect.left, rect.top, width, height, extent, radius)
        self._present(rect.left, rect.top, width, height, extent,
                      (bar_x, bar_y, bar_width, bar_height, radius), round(8 * scale))
        region = GDI.CreateRoundRectRgn(0, 0, bar_width + 1, bar_height + 1, radius * 2, radius * 2)
        if not USER.SetWindowRgn(self.toolbar, region, True):
            GDI.DeleteObject(region)
        USER.SetWindowPos(self.frame, W.HWND(-1), rect.left, rect.top, width, height,
                          0x10 | (0x80 if self.job.state == 'paused' else 0x40))
        USER.SetWindowPos(self.toolbar, W.HWND(-1), rect.left + bar_x, rect.top + bar_y,
                          bar_width, bar_height, 0x10 | 0x40)
        USER.SetWindowPos(self.button, None, 0, 0, bar_width, bar_height, 0x10 | 0x4)
        USER.SetWindowTextW(self.button, text)
        signature(USER,'EnableWindow',W.BOOL,W.HWND,W.BOOL)
        USER.EnableWindow(self.button,not self.busy)
        USER.InvalidateRect(self.button, None, False)
        self.last_layout = layout

    def _escape(self):
        # A physical Escape is never swallowed or logged. Its queued action is
        # checked against the current desktop on the normal message-pump thread.
        current = self.desktops.dll.GetCurrentDesktopNumber()
        foreground_class = C.create_unicode_buffer(256)
        USER.GetClassNameW(USER.GetForegroundWindow(), foreground_class, len(foreground_class))
        if foreground_class.value in ('MultitaskingViewFrame', 'XamlExplorerHostIslandWindow'):
            return  # Escape closing Task View is navigation, not manual takeover.
        if (current >= 0 and self.job.state == 'running'
                and str(self.desktops.dll.GetDesktopIdByNumber(current)) == self.job.desktop):
            self._begin_action(pause=True)

    def _begin_action(self, pause=False):
        if not self.busy and not self.closed:
            self.busy = True
            USER.PostMessageW(self.hwnd,LAYOUT_MESSAGE,0,0)
            threading.Thread(target=self._action, args=(pause,), daemon=True).start()

    def _run(self):
        USER.SetThreadDpiAwarenessContext(C.c_void_p(-4))
        instance = KERNEL.GetModuleHandleW(None)
        self.name = 'AgentDesktops-' + self.job.lease
        self.painter=None

        @WNDPROC
        def procedure(hwnd, message, wparam, lparam):
            if message == 0x84 and hwnd == self.frame:
                return -1
            if message == 0x21:
                return 3
            if message == 0x111 and (wparam & 0xFFFF) == 100:
                self._begin_action()
                return 0
            if message == ESCAPE_MESSAGE:
                self._escape()
                return 0
            if message in (0x113,LAYOUT_MESSAGE):
                try:
                    self._layout()
                except Exception as error:
                    self._hide()
                    self.job.error = str(error)
                return 0
            if message == 0x2B:  # Native owner-drawn button retains UIA and Invoke.
                item = C.cast(lparam, C.POINTER(DRAWITEM)).contents
                if self.painter.fonts:
                    self.painter.paint(item.dc,item.rect.right-item.rect.left,item.rect.bottom-item.rect.top,
                        self.job.label,self.job.state,self.busy,item.state)
                    self.draw_font_face=self.painter.face
                return 1
            if message == 0xF:
                paint = PAINT()
                USER.BeginPaint(hwnd, C.byref(paint))
                USER.EndPaint(hwnd, C.byref(paint))
                return 0
            if message == 0x10:
                USER.DestroyWindow(hwnd)
                return 0
            if message == 2 and hwnd == self.hwnd:
                USER.KillTimer(hwnd, 1)
                USER.PostQuitMessage(0)
                return 0
            return USER.DefWindowProcW(hwnd, message, wparam, lparam)

        @HOOKPROC
        def keyboard(code, wparam, lparam):
            if code >= 0 and wparam in (0x100, 0x104):
                event = C.cast(lparam, C.POINTER(KEYBOARD)).contents
                if event.key == 0x1B and not event.flags & 0x10:
                    USER.PostMessageW(self.hwnd, ESCAPE_MESSAGE, 0, 0)
            return USER.CallNextHookEx(None, code, wparam, lparam)

        self.procedure, self.keyboard = procedure, keyboard
        try:
            self.painter=BannerPainter()
            window_class = WNDCLASS(0, procedure, 0, 0, instance, None, None, None, None, self.name)
            if not USER.RegisterClassW(C.byref(window_class)):
                raise C.WinError(C.get_last_error())
            self.hwnd = USER.CreateWindowExW(0, self.name, 'AgentDesktops · ' + self.job.label,
                0, 0, 0, 1, 1, W.HWND(-3), None, instance, None)
            if not self.hwnd:
                raise C.WinError(C.get_last_error())
            self.hook = USER.SetWindowsHookExW(13, keyboard, instance, 0)
            if not self.hook:
                raise C.WinError(C.get_last_error())
            USER.SetTimer(self.hwnd, 1, 100, None)
            self.ready.set()
            message = W.MSG()
            while USER.GetMessageW(C.byref(message), None, 0, 0) > 0:
                USER.TranslateMessage(C.byref(message))
                USER.DispatchMessageW(C.byref(message))
        except Exception as error:
            self.error = str(error)
        finally:
            self.ready.set()
            if self.hook:
                USER.UnhookWindowsHookEx(self.hook)
            for hwnd in (self.toolbar, self.frame, self.hwnd):
                if hwnd and USER.IsWindow(hwnd):
                    USER.DestroyWindow(hwnd)
            self.hwnd = None
            USER.UnregisterClassW(self.name, instance)
            if self.painter:self.painter.close()

    def _action(self, pause):
        try:
            (self.pause if pause else self.toggle)()
        except Exception as error:
            self.job.error = str(error)
        finally:
            self.busy = False
            if self.hwnd and not self.closed:USER.PostMessageW(self.hwnd,LAYOUT_MESSAGE,0,0)

    def close(self):
        self.closed=True
        if self.hwnd:
            USER.PostMessageW(self.hwnd, 0x10, 0, 0)
            self.thread.join(timeout=3)
