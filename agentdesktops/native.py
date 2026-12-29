"""Windows desktop ownership and process identity, without synthesized OS input."""
import ctypes as C
from ctypes import wintypes as W
from pathlib import Path
import uuid
import os
import time

USER = C.WinDLL("user32", use_last_error=True)
KERNEL = C.WinDLL("kernel32", use_last_error=True)
GDI = C.WinDLL("gdi32", use_last_error=True)
OLE = C.WinDLL("ole32")
DWM = C.WinDLL("dwmapi")
ENUM = C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)


class GUID(C.Structure):
    _fields_ = [("data1", W.DWORD), ("data2", W.WORD), ("data3", W.WORD), ("data4", C.c_ubyte * 8)]

    def __str__(self):
        return str(uuid.UUID(bytes_le=bytes(self)))

    @classmethod
    def parse(cls, value):
        return cls.from_buffer_copy(uuid.UUID(value).bytes_le)


def signature(dll, name, result, *args):
    fn = getattr(dll, name)
    fn.restype = result
    fn.argtypes = args
    return fn


def public_desktop_method(index, hwnd, identity=None):
    signature(OLE, "CoInitializeEx", C.c_long, C.c_void_p, W.DWORD)
    signature(OLE, "CoCreateInstance", C.c_long, C.POINTER(GUID), C.c_void_p,
              W.DWORD, C.POINTER(GUID), C.POINTER(C.c_void_p))
    initialized = False
    instance = C.c_void_p()
    try:
        status = OLE.CoInitializeEx(None, 2)
        initialized = status >= 0
        if status < 0 and status != -2147417850:  # Existing MTA is valid; do not uninitialize it.
            raise OSError(status, "Cannot initialize Windows desktop COM access")
        clsid = GUID.parse("aa509086-5ca9-4c25-8f95-589d3c07b48a")
        iid = GUID.parse("a5cd92ff-29be-454c-8d04-d82879fb3f1b")
        status = OLE.CoCreateInstance(C.byref(clsid), None, 1, C.byref(iid), C.byref(instance))
        if status < 0:
            raise OSError(status, "Cannot access the Windows virtual desktop manager")
        table = C.cast(instance, C.POINTER(C.POINTER(C.c_void_p))).contents
        method = C.WINFUNCTYPE(C.c_long, C.c_void_p, W.HWND, C.POINTER(GUID))(table[index])
        desktop = GUID.parse(identity) if identity else GUID()
        status = method(instance, hwnd, C.byref(desktop))
        if status < 0:
            raise OSError(status, "Windows virtual desktop operation failed")
        return str(desktop)
    finally:
        if instance.value:
            table = C.cast(instance, C.POINTER(C.POINTER(C.c_void_p))).contents
            C.WINFUNCTYPE(W.ULONG, C.c_void_p)(table[2])(instance)
        if initialized:
            OLE.CoUninitialize()


signature(USER, "EnumWindows", W.BOOL, ENUM, W.LPARAM)
signature(USER, "GetWindowThreadProcessId", W.DWORD, W.HWND, C.POINTER(W.DWORD))
signature(USER, "GetWindowTextLengthW", C.c_int, W.HWND)
signature(USER, "GetWindowTextW", C.c_int, W.HWND, W.LPWSTR, C.c_int)
signature(USER, "GetClassNameW", C.c_int, W.HWND, W.LPWSTR, C.c_int)
signature(USER, "IsWindowVisible", W.BOOL, W.HWND)
signature(USER, "IsWindowEnabled", W.BOOL, W.HWND)
signature(USER, "IsWindow", W.BOOL, W.HWND)
signature(USER, "OpenInputDesktop", W.HANDLE, W.DWORD, W.BOOL, W.DWORD)
signature(USER, "CloseDesktop", W.BOOL, W.HANDLE)
signature(USER, "GetUserObjectInformationW", W.BOOL, W.HANDLE, C.c_int, C.c_void_p, W.DWORD, C.POINTER(W.DWORD))
signature(USER, "GetAncestor", W.HWND, W.HWND, W.UINT)
signature(USER, "GetWindow", W.HWND, W.HWND, W.UINT)
signature(USER, "GetDpiForWindow", W.UINT, W.HWND)
signature(USER, "GetPropW", W.HANDLE, W.HWND, W.LPCWSTR)
signature(USER, "SetPropW", W.BOOL, W.HWND, W.LPCWSTR, W.HANDLE)
signature(USER, "IsWindow", W.BOOL, W.HWND)
signature(USER, "GetForegroundWindow", W.HWND)
signature(USER, "ShowWindow", W.BOOL, W.HWND, C.c_int)
signature(USER, "GetClientRect", W.BOOL, W.HWND, C.POINTER(W.RECT))
signature(USER, "ClientToScreen", W.BOOL, W.HWND, C.POINTER(W.POINT))
signature(USER, "GetWindowRect", W.BOOL, W.HWND, C.POINTER(W.RECT))
signature(USER, "PostMessageW", W.BOOL, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
signature(USER, "GetWindowLongPtrW", C.c_ssize_t, W.HWND, C.c_int)
signature(USER, "SetWindowLongPtrW", C.c_ssize_t, W.HWND, C.c_int, C.c_ssize_t)
signature(USER, "SetLayeredWindowAttributes", W.BOOL, W.HWND, W.DWORD, C.c_ubyte, W.DWORD)
signature(USER, "GetCursorPos", W.BOOL, C.POINTER(W.POINT))
signature(DWM, "DwmGetWindowAttribute", C.c_long, W.HWND, W.DWORD, C.c_void_p, W.DWORD)
signature(USER, "SetProcessDpiAwarenessContext", W.BOOL, C.c_void_p)
signature(USER, "SetThreadDpiAwarenessContext", C.c_void_p, C.c_void_p)
USER.SetProcessDpiAwarenessContext(C.c_void_p(-4))
USER.SetThreadDpiAwarenessContext(C.c_void_p(-4))
signature(USER, "WaitForInputIdle", W.DWORD, W.HANDLE, W.DWORD)
signature(KERNEL, "OpenProcess", W.HANDLE, W.DWORD, W.BOOL, W.DWORD)
signature(KERNEL, "GetProcessTimes", W.BOOL, W.HANDLE, C.POINTER(W.FILETIME), C.POINTER(W.FILETIME), C.POINTER(W.FILETIME), C.POINTER(W.FILETIME))
signature(KERNEL, "WaitForSingleObject", W.DWORD, W.HANDLE, W.DWORD)
signature(KERNEL, "CloseHandle", W.BOOL, W.HANDLE)
signature(KERNEL, "CreateMutexW", W.HANDLE, C.c_void_p, W.BOOL, W.LPCWSTR)
signature(KERNEL, "ReleaseMutex", W.BOOL, W.HANDLE)


def _process_identity(pid):
    handle = KERNEL.OpenProcess(0x101000, False, pid)
    if not handle:
        raise C.WinError(C.get_last_error())
    try:
        times = [W.FILETIME() for _ in range(4)]
        if not KERNEL.GetProcessTimes(handle, *(C.byref(t) for t in times)):
            raise C.WinError(C.get_last_error())
        token=str((times[0].dwHighDateTime << 32) | times[0].dwLowDateTime)
        return token,KERNEL.WaitForSingleObject(handle,0)==258
    finally:
        KERNEL.CloseHandle(handle)


def creation_token(pid):
    return _process_identity(pid)[0]


def require_identity(pid, token):
    actual,alive=_process_identity(pid)
    if not alive or actual != str(token):
        raise RuntimeError("The original application exited or its PID was reused")


def window_pid(hwnd):
    pid = W.DWORD()
    if not USER.IsWindow(hwnd) or not USER.GetWindowThreadProcessId(hwnd, C.byref(pid)):
        raise RuntimeError("The target window no longer exists")
    return pid.value


def windows(pids, include_hidden=False):
    USER.SetThreadDpiAwarenessContext(C.c_void_p(-4))
    found = []

    @ENUM
    def visit(hwnd, _):
        pid = W.DWORD()
        USER.GetWindowThreadProcessId(hwnd, C.byref(pid))
        if (pids is None or pid.value in pids) and (include_hidden or USER.IsWindowVisible(hwnd)):
            class_name = C.create_unicode_buffer(256)
            USER.GetClassNameW(hwnd, class_name, len(class_name))
            if (USER.GetWindowLongPtrW(hwnd, -20) & 0x80
                    or class_name.value in ("IME", "MSCTFIME UI", "PROTOINPUTUI", "PROTORAWINPUT")):
                return True
            length = min(USER.GetWindowTextLengthW(hwnd), 8192)
            title = C.create_unicode_buffer(length + 1)
            USER.GetWindowTextW(hwnd, title, len(title))
            rect = W.RECT()
            USER.GetWindowRect(hwnd, C.byref(rect))
            if rect.right > rect.left and rect.bottom > rect.top:
                found.append({"hwnd": int(hwnd), "pid": pid.value, "title": title.value,
                              "enabled": bool(USER.IsWindowEnabled(hwnd)),"owner":int(USER.GetWindow(hwnd,4) or 0),
                              "class_name":class_name.value,"dpi":int(USER.GetDpiForWindow(hwnd) or 96)})
        return True

    USER.EnumWindows(visit, 0)
    return found


def session_status():
    desktop=USER.OpenInputDesktop(0,False,1)
    if not desktop:return {'interactive':False,'reason':'input-desktop-unavailable','error_code':C.get_last_error()}
    try:
        name=C.create_unicode_buffer(256);length=W.DWORD()
        if not USER.GetUserObjectInformationW(desktop,2,name,C.sizeof(name),C.byref(length)):
            return {'interactive':False,'reason':'input-desktop-unavailable','error_code':C.get_last_error()}
        return {'interactive':name.value.lower()=='default','reason':None if name.value.lower()=='default' else 'protected-input-desktop'}
    finally:USER.CloseDesktop(desktop)


def window_generation(hwnd,create=False):
    if not USER.IsWindow(hwnd):raise RuntimeError('The observed window no longer exists')
    name='AgentDesktops.Observation.Generation'
    value=USER.GetPropW(hwnd,name)
    if not value and create:
        value=(uuid.uuid4().int & ((1<<63)-1)) or 1
        if not USER.SetPropW(hwnd,name,value):raise C.WinError(C.get_last_error())
    return int(value) if value else None


def client_bounds(hwnd):
    USER.SetThreadDpiAwarenessContext(C.c_void_p(-4))
    rect, point = W.RECT(), W.POINT()
    if not USER.GetClientRect(hwnd, C.byref(rect)) or not USER.ClientToScreen(hwnd, C.byref(point)):
        raise C.WinError(C.get_last_error())
    return {"x": point.x, "y": point.y, "width": rect.right, "height": rect.bottom}


def cloaking(hwnd):
    flags = W.DWORD()
    status = DWM.DwmGetWindowAttribute(hwnd, 14, C.byref(flags), C.sizeof(flags))
    if status < 0:
        raise OSError(status, "Cannot inspect window cloaking")
    return flags.value


class PROCESSENTRY(C.Structure):
    _fields_ = [("size", W.DWORD), ("usage", W.DWORD), ("pid", W.DWORD),
                ("heap", C.c_size_t), ("module", W.DWORD), ("threads", W.DWORD),
                ("parent", W.DWORD), ("priority", W.LONG), ("flags", W.DWORD),
                ("name", W.WCHAR * 260)]


signature(KERNEL, "CreateToolhelp32Snapshot", W.HANDLE, W.DWORD, W.DWORD)
signature(KERNEL, "Process32FirstW", W.BOOL, W.HANDLE, C.POINTER(PROCESSENTRY))
signature(KERNEL, "Process32NextW", W.BOOL, W.HANDLE, C.POINTER(PROCESSENTRY))


def descendants(owned):
    """Only adopt new descendants while the retained parent identity is alive."""
    handle = KERNEL.CreateToolhelp32Snapshot(2, 0)
    if handle == C.c_void_p(-1).value:
        raise C.WinError(C.get_last_error())
    entries = []
    entry = PROCESSENTRY()
    entry.size = C.sizeof(entry)
    try:
        more = KERNEL.Process32FirstW(handle, C.byref(entry))
        while more:
            entries.append((entry.pid, entry.parent))
            more = KERNEL.Process32NextW(handle, C.byref(entry))
    finally:
        KERNEL.CloseHandle(handle)
    result = dict(owned)
    for _ in range(16):
        added = False
        for pid, parent in entries:
            if parent not in result or pid in result:
                continue
            try:
                require_identity(parent, result[parent])
                token = creation_token(pid)
                if int(token) >= int(result[parent]):
                    result[pid] = token
                    added = True
            except (OSError, RuntimeError):
                continue
        if not added:
            break
    return result


class Desktops:
    def __init__(self, path, allow_navigation=False):
        self.allow_navigation = allow_navigation
        self.navigation_calls = 0
        self.path = str(Path(path).resolve(strict=True))
        self.dll = C.CDLL(self.path)
        signature(self.dll, "GetDesktopCount", C.c_int)
        signature(self.dll, "GetCurrentDesktopNumber", C.c_int)
        signature(self.dll, "GetDesktopIdByNumber", GUID, C.c_int)
        signature(self.dll, "GetDesktopNumberById", C.c_int, GUID)
        signature(self.dll, "GetWindowDesktopId", GUID, W.HWND)
        signature(self.dll, "CreateDesktop", C.c_int)
        signature(self.dll, "SetDesktopName", C.c_int, C.c_int, C.c_char_p)
        signature(self.dll, "GetDesktopName", C.c_int, C.c_int, C.c_void_p, C.c_size_t)
        signature(self.dll, "MoveWindowToDesktopNumber", C.c_int, W.HWND, C.c_int)
        self._go_to_number = signature(self.dll, "GoToDesktopNumber", C.c_int, C.c_int)
        self.dll.GoToDesktopNumber = self._visit_number
        signature(self.dll, "RemoveDesktop", C.c_int, C.c_int, C.c_int)
        signature(self.dll, "IsPinnedWindow", C.c_int, W.HWND)
        signature(self.dll, "IsPinnedApp", C.c_int, W.HWND)
        if self.dll.GetDesktopCount() < 1:
            raise RuntimeError("VirtualDesktopAccessor is incompatible with this Windows build/session")

    def _visit_number(self, number):
        if not self.allow_navigation:
            raise RuntimeError("Desktop switching is disabled. The user chooses when to visit with Win+Tab.")
        self.navigation_calls += 1
        return self._go_to_number(number)

    def create(self, name):
        number = self.dll.CreateDesktop()
        if number < 0:
            raise RuntimeError("Windows could not create the agent desktop")
        identity = str(self.dll.GetDesktopIdByNumber(number))
        if identity == str(uuid.UUID(int=0)):
            raise RuntimeError("Windows did not return a valid desktop identity")
        if self.dll.SetDesktopName(number, name.encode("utf-8")) < 0:
            raise RuntimeError("Windows could not name the agent desktop")
        self.number(identity)
        return identity

    def number(self, identity):
        # Shell can briefly return -1 after creation or a change in desktop order.
        # Only repeat the lookup, never replay a move, removal or input.
        guid = GUID.parse(identity)
        for delay in (0, .03, .08, .16, .25):
            if delay:
                time.sleep(delay)
            number = self.dll.GetDesktopNumberById(guid)
            if number >= 0 and str(self.dll.GetDesktopIdByNumber(number)) == identity:
                return number
        raise RuntimeError("The assigned desktop was removed or cannot be verified")

    def window_desktop(self, hwnd):
        return public_desktop_method(4, hwnd)

    def move(self, hwnd, identity):
        if self.dll.IsPinnedWindow(hwnd) == 1 or self.dll.IsPinnedApp(hwnd) == 1:
            raise RuntimeError("A pinned/shared application cannot belong to one agent desktop")
        self.number(identity)
        try:
            public_desktop_method(5, hwnd, identity)
        except OSError:
            if self.dll.MoveWindowToDesktopNumber(hwnd, self.number(identity)) < 0:
                raise RuntimeError("Windows rejected the window desktop assignment")
        if self.window_desktop(hwnd) != identity:
            raise RuntimeError("Window desktop assignment did not take effect")

    def show_assigned(self, hwnd, identity):
        import time
        style = USER.GetWindowLongPtrW(hwnd, -20)
        initially_hidden = not USER.IsWindowVisible(hwnd)
        if initially_hidden:
            USER.SetWindowLongPtrW(hwnd, -20, style | 0x80000)
            if not USER.SetLayeredWindowAttributes(hwnd, 0, 0, 2):
                raise C.WinError(C.get_last_error())
            USER.ShowWindow(hwnd, 4)
            deadline = time.monotonic() + 3
            while True:
                try:
                    self.window_desktop(hwnd)
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        raise
                    time.sleep(0.02)
        deadline = time.monotonic() + 3
        while True:
            try:
                self.move(hwnd, identity)
                break
            except (OSError, RuntimeError):
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.02)
        if initially_hidden:
            USER.SetLayeredWindowAttributes(hwnd, 0, 255, 2)
            USER.SetWindowLongPtrW(hwnd, -20, style)

    def require_window(self, hwnd, pid, token, identity):
        require_identity(pid, token)
        if window_pid(hwnd) != pid or self.window_desktop(hwnd) != identity:
            raise RuntimeError("Window is outside the assigned job")

    def inspect(self):
        count = self.dll.GetDesktopCount()
        current = self.dll.GetCurrentDesktopNumber()
        if count < 1 or not 0 <= current < count:
            raise RuntimeError("The Windows desktop service is unavailable. Restart the broker and inspect the paused jobs.")
        items = []
        for number in range(count):
            name = C.create_string_buffer(1024)
            self.dll.GetDesktopName(number, name, len(name))
            items.append({"number": number, "id": str(self.dll.GetDesktopIdByNumber(number)),
                          "name": name.value.decode("utf-8", errors="replace")})
        return {"count": count, "current": current, "desktops": items}

    def remove_if_empty(self, identity):
        number = self.number(identity)
        current = self.dll.GetCurrentDesktopNumber()
        if number == current:
            return False
        for window in windows(None,True):
            try:
                if self.window_desktop(window["hwnd"]) == identity:
                    return False
            except OSError:
                continue
        if self.number(identity) != number or self.dll.GetCurrentDesktopNumber() != current or current < 0:
            return False
        return self.dll.RemoveDesktop(number, current) >= 0
