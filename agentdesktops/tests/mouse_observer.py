"""Read-only test observer. Records counts, never keys or input contents."""
import ctypes as C
from ctypes import wintypes as W
import threading

from agentdesktops.native import USER, KERNEL, signature
from agentdesktops.indicator import RESULT

HOOK = C.WINFUNCTYPE(RESULT, C.c_int, W.WPARAM, W.LPARAM)


class MouseData(C.Structure):
    _fields_ = [("point", W.POINT), ("data", W.DWORD), ("flags", W.DWORD),
                ("time", W.DWORD), ("extra", C.c_size_t)]


class KeyboardData(C.Structure):
    _fields_ = [("key", W.DWORD), ("scan", W.DWORD), ("flags", W.DWORD),
                ("time", W.DWORD), ("extra", C.c_size_t)]


signature(USER, "SetWindowsHookExW", W.HANDLE, C.c_int, HOOK, W.HINSTANCE, W.DWORD)
signature(USER, "CallNextHookEx", RESULT, W.HANDLE, C.c_int, W.WPARAM, W.LPARAM)
signature(USER, "UnhookWindowsHookEx", W.BOOL, W.HANDLE)
signature(USER, "PostThreadMessageW", W.BOOL, W.DWORD, W.UINT, W.WPARAM, W.LPARAM)
signature(KERNEL, "GetCurrentThreadId", W.DWORD)


class MouseObserver:
    def __init__(self):
        self.injected = 0
        self.physical = 0
        self.keyboard_physical = 0
        self.keyboard_injected = 0
        self.ready = threading.Event()
        self.error = None
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        if not self.ready.wait(3) or self.error:
            raise RuntimeError(self.error or "Mouse observer did not start")

    def _run(self):
        self.thread_id = KERNEL.GetCurrentThreadId()

        @HOOK
        def observe(code, message, value):
            if code >= 0 and message == 0x200:
                packet = C.cast(value, C.POINTER(MouseData)).contents
                if packet.flags & 1:
                    self.injected += 1
                else:
                    self.physical += 1
            return USER.CallNextHookEx(None, code, message, value)

        self.callback = observe
        @HOOK
        def keyboard(code, message, value):
            if code >= 0 and message in (0x100, 0x104):
                packet = C.cast(value, C.POINTER(KeyboardData)).contents
                if packet.flags & 0x10:
                    self.keyboard_injected += 1
                else:
                    self.keyboard_physical += 1
            return USER.CallNextHookEx(None, code, message, value)

        self.keyboard_callback = keyboard
        handle = USER.SetWindowsHookExW(14, observe, KERNEL.GetModuleHandleW(None), 0)
        keyboard_handle = USER.SetWindowsHookExW(13, keyboard, KERNEL.GetModuleHandleW(None), 0)
        if not handle or not keyboard_handle:
            self.error = str(C.WinError(C.get_last_error()))
            self.ready.set()
            if handle:
                USER.UnhookWindowsHookEx(handle)
            if keyboard_handle:
                USER.UnhookWindowsHookEx(keyboard_handle)
            return
        message = W.MSG()
        self.ready.set()
        try:
            while USER.GetMessageW(C.byref(message), None, 0, 0) > 0:
                USER.TranslateMessage(C.byref(message))
                USER.DispatchMessageW(C.byref(message))
        finally:
            USER.UnhookWindowsHookEx(handle)
            USER.UnhookWindowsHookEx(keyboard_handle)

    def close(self):
        USER.PostThreadMessageW(self.thread_id, 0x12, 0, 0)
        self.thread.join(timeout=3)
