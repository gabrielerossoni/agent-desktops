"""Arm a process-local DWM visibility guard before resuming a new application."""
import ctypes as C
from ctypes import wintypes as W
import os
from pathlib import Path
import secrets
import subprocess
from types import SimpleNamespace

from . import native

KERNEL, USER = native.KERNEL, native.USER
native.signature(KERNEL, "CreateFileMappingW", W.HANDLE, W.HANDLE, C.c_void_p, W.DWORD, W.DWORD, W.DWORD, W.LPCWSTR)
native.signature(KERNEL, "MapViewOfFile", C.c_void_p, W.HANDLE, W.DWORD, W.DWORD, W.DWORD, C.c_size_t)
native.signature(KERNEL, "UnmapViewOfFile", W.BOOL, C.c_void_p)
native.signature(KERNEL, "CreateEventW", W.HANDLE, C.c_void_p, W.BOOL, W.BOOL, W.LPCWSTR)
native.signature(KERNEL, 'OpenEventW', W.HANDLE, W.DWORD, W.BOOL, W.LPCWSTR)
native.signature(KERNEL, "SetEvent", W.BOOL, W.HANDLE)
native.signature(KERNEL, "OpenThread", W.HANDLE, W.DWORD, W.BOOL, W.DWORD)
native.signature(KERNEL, "ResumeThread", W.DWORD, W.HANDLE)
native.signature(KERNEL, "IsWow64Process2", W.BOOL, W.HANDLE, C.POINTER(W.WORD), C.POINTER(W.WORD))
native.signature(USER, "GetPropW", W.HANDLE, W.HWND, W.LPCWSTR)
native.signature(USER, "RegisterWindowMessageW", W.UINT, W.LPCWSTR)
native.signature(USER, "SendMessageTimeoutW", C.c_ssize_t, W.HWND, W.UINT, W.WPARAM, W.LPARAM,
                 W.UINT, W.UINT, C.POINTER(C.c_size_t))


class Config(C.Structure):
    _pack_ = 1
    _fields_ = [("magic", C.c_uint32), ("pid", C.c_uint32), ("creation", C.c_uint64),
                ("cookie", C.c_uint32), ("enabled", C.c_uint32), ("manual", C.c_uint32),
                ('owner_pid', C.c_uint32), ('owner_creation', C.c_uint64),
                ('host_pid',C.c_uint32),('reserved',C.c_uint32),('host_creation',C.c_uint64)]


class ThreadEntry(C.Structure):
    _fields_ = [("size", W.DWORD), ("usage", W.DWORD), ("tid", W.DWORD), ("pid", W.DWORD),
                ("priority", W.LONG), ("delta", W.LONG), ("flags", W.DWORD)]


native.signature(KERNEL, "Thread32First", W.BOOL, W.HANDLE, C.POINTER(ThreadEntry))
native.signature(KERNEL, "Thread32Next", W.BOOL, W.HANDLE, C.POINTER(ThreadEntry))


def initial_thread(pid):
    snapshot = KERNEL.CreateToolhelp32Snapshot(4, 0)
    if snapshot == C.c_void_p(-1).value:
        raise C.WinError(C.get_last_error())
    entry = ThreadEntry()
    entry.size = C.sizeof(entry)
    try:
        more = KERNEL.Thread32First(snapshot, C.byref(entry))
        while more:
            if entry.pid == pid:
                return entry.tid
            more = KERNEL.Thread32Next(snapshot, C.byref(entry))
    finally:
        KERNEL.CloseHandle(snapshot)
    raise RuntimeError("The suspended application has no initial thread")


class LaunchGuard:
    def __init__(self, process, root, resume=True, owned_handle=False):
        self.process, self.root = process, Path(root)
        self.handles = []
        self.view = None
        self.host = None
        self.config = None
        self.closed = False
        self.gate = None
        self.gate_exempt = False
        self.process_prepared = False
        self.owned_handle = owned_handle
        try:
            self._start(resume)
        except Exception:
            self.close()
            raise

    def _handle(self, handle):
        if not handle:
            raise C.WinError(C.get_last_error())
        self.handles.append(handle)
        return handle

    @classmethod
    def attach(cls, pid, token, root):
        native.require_identity(pid, token)
        handle = KERNEL.OpenProcess(0x101400, False, pid)
        if not handle:
            raise C.WinError(C.get_last_error())
        return cls(SimpleNamespace(pid=pid, _handle=handle), root, resume=False, owned_handle=True)

    def _start(self, resume):
        pid = self.process.pid
        machine, native_machine = W.WORD(), W.WORD()
        if not KERNEL.IsWow64Process2(int(self.process._handle), C.byref(machine), C.byref(native_machine)):
            raise C.WinError(C.get_last_error())
        bits = "32" if machine.value == 0x14C else "64"
        self.bits = bits
        directory = self.root / "bin/agentdesktops"
        if (self.root/'release-layout.json').exists():directory=self.root/'runtime/guards'
        self.directory=directory
        host, library = directory / ("guard-host" + bits + ".exe"), directory / ("guard" + bits + ".dll")
        if not host.is_file() or not library.is_file():
            raise RuntimeError("Build the native launch guard before launching applications")
        name = f'Local\\AgentDesktops.LaunchGuard.{pid}.{native.creation_token(pid)}'
        mapping = self._handle(KERNEL.CreateFileMappingW(C.c_void_p(-1), None, 4, 0, C.sizeof(Config), name))
        existing = C.get_last_error() == 183
        self.view = KERNEL.MapViewOfFile(mapping, 6, 0, 0, C.sizeof(Config))
        if not self.view:
            raise C.WinError(C.get_last_error())
        config = Config.from_address(self.view)
        if existing and (config.magic != 0x41444732 or config.pid != pid
                or config.creation != int(native.creation_token(pid))):
            raise RuntimeError("The process already has a launch guard owner")
        from .process_ref import ProcessRef
        orphan_host=None
        if existing and config.enabled:
            try:owner=ProcessRef(config.owner_pid,str(config.owner_creation))
            except OSError as error:
                if getattr(error,'winerror',None) not in (6,87,1168):raise
                owner=None
            except RuntimeError:owner=None
            if owner is not None:
                owner.close()
                raise RuntimeError('Another live guardian owns this process')
            try:orphan_host=ProcessRef(config.host_pid,str(config.host_creation))
            except (OSError,RuntimeError):pass
        self.config = config
        self.config.magic, self.config.pid = 0x41444732, pid
        self.config.creation = int(native.creation_token(pid))
        if not existing:self.config.cookie=secrets.randbits(31)+1
        self.config.owner_pid, self.config.owner_creation = os.getpid(), int(native.creation_token(os.getpid()))
        self.config.enabled=1
        self.cookie = int(self.config.cookie)
        suffix = str(pid) + "." + str(self.cookie)
        ready_name = "Local\\AgentDesktops.GuardReady." + suffix
        stop_name = "Local\\AgentDesktops.GuardStop." + suffix
        if orphan_host is not None:
            self.host=orphan_host
            self.stop_event=self._handle(KERNEL.OpenEventW(2,False,stop_name))
            self.process_prepared=True
            return
        ready = self._handle(KERNEL.CreateEventW(None, True, False, ready_name))
        self.stop_event = self._handle(KERNEL.CreateEventW(None, True, False, stop_name))
        tid = initial_thread(pid)
        self.host = subprocess.Popen([str(host), str(pid), str(tid), str(library), ready_name, stop_name, str(os.getpid())],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW)
        self.config.host_pid,self.config.host_creation=self.host.pid,int(native.creation_token(self.host.pid))
        if KERNEL.WaitForSingleObject(ready, 5000) != 0:
            raise RuntimeError("The visibility guard could not be armed before application startup; host exit=" + str(self.host.poll()))
        if not resume:
            return
        self.resume_initial()

    def resume_initial(self):
        tid=initial_thread(self.process.pid)
        thread = KERNEL.OpenThread(2, False, tid)
        if not thread:
            raise C.WinError(C.get_last_error())
        try:
            if KERNEL.ResumeThread(thread) == 0xFFFFFFFF:
                raise C.WinError(C.get_last_error())
        finally:
            KERNEL.CloseHandle(thread)

    def adopt(self, hwnd, desktops, identity):
        native.require_identity(self.process.pid, str(self.config.creation))
        if native.window_pid(hwnd) != self.process.pid or desktops.window_desktop(hwnd) != identity:
            raise RuntimeError("A recovered window left its assigned job")
        result = C.c_size_t()
        message = USER.RegisterWindowMessageW("AgentDesktops.Guard.Adopt")
        USER.SendMessageTimeoutW(hwnd, message, self.cookie, 0, 3, 3000, C.byref(result))
        if USER.GetPropW(hwnd, "AgentDesktops.Guard.Assigned") != self.cookie:
            raise RuntimeError("The recovered application could not restore its visibility guard")

    def assigned(self, hwnd, desktops, identity):
        native.require_identity(self.process.pid, str(self.config.creation))
        if self.gate_exempt:
            raise RuntimeError('A kernel-restricted headless process cannot own a GUI window')
        if self.gate is None:
            from .process_gate import Channel
            self.gate=Channel(self.process.pid,self.config.creation)
        if self.gate.gate.ready != 1:
            raise RuntimeError('The pre-loader process guard has not acknowledged readiness')
        if native.window_pid(hwnd) != self.process.pid or desktops.window_desktop(hwnd) != identity:
            raise RuntimeError("The guarded window is outside the assigned job")
        cookie = USER.GetPropW(hwnd, "AgentDesktops.Guard.Cookie")
        assigned = USER.GetPropW(hwnd, "AgentDesktops.Guard.Assigned")
        if assigned == self.cookie:
            return
        if cookie != self.cookie:
            USER.ShowWindow(hwnd, 0)
            raise RuntimeError("The application did not acknowledge its pre-display visibility guard")
        if USER.GetPropW(hwnd, 'AgentDesktops.Guard.ProtectionHooks') != 7:
            raise RuntimeError('The application could not arm its focus and notification-sound protection; it remains hidden')
        result = C.c_size_t()
        message = USER.RegisterWindowMessageW("AgentDesktops.Guard.Release")
        if not USER.SendMessageTimeoutW(hwnd, message, self.cookie, 0, 3, 3000, C.byref(result)):
            raise RuntimeError("The guarded application did not acknowledge its desktop assignment")
        if USER.GetPropW(hwnd, "AgentDesktops.Guard.Assigned") != self.cookie:
            raise RuntimeError("The application remained hidden after assignment")

    def prepare_view(self, hwnd):
        if USER.GetPropW(hwnd, "AgentDesktops.Guard.Cookie") != self.cookie:
            raise RuntimeError("The application did not acknowledge its pre-display guard")
        result = C.c_size_t()
        message = USER.RegisterWindowMessageW("AgentDesktops.Guard.PrepareView")
        if not USER.SendMessageTimeoutW(hwnd, message, self.cookie, 0, 3, 3000, C.byref(result)):
            raise RuntimeError("The guarded application could not register its hidden window")
        if USER.GetPropW(hwnd, "AgentDesktops.Guard.AlphaMode") != self.cookie:
            raise RuntimeError("This application cannot register a transparent desktop view")

    def set_interactive(self, interactive):
        self.config.manual = int(interactive)
        message = USER.RegisterWindowMessageW("AgentDesktops.Guard.Manual")
        for window in native.windows({self.process.pid}, True):
            result = C.c_size_t()
            USER.SendMessageTimeoutW(window["hwnd"], message, self.cookie, 0, 3, 1000, C.byref(result))

    def close(self):
        if self.closed:
            return
        self.closed = True
        if self.gate is not None:
            self.gate.close()
            self.gate=None
        if getattr(self, 'external', False):
            self.config = None
            if self.view:KERNEL.UnmapViewOfFile(self.view)
            for handle in self.handles:KERNEL.CloseHandle(handle)
            self.process.close()
            self.host.close()
            return
        if hasattr(self, "stop_event"):
            KERNEL.SetEvent(self.stop_event)
        if self.host is not None:
            try:
                self.host.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.host.kill()
                self.host.wait(timeout=3)
        if self.config is not None:
            self.config.enabled = 0
            self.config = None
        if self.view:
            KERNEL.UnmapViewOfFile(self.view)
        for handle in reversed(self.handles):
            KERNEL.CloseHandle(handle)
        if self.owned_handle:
            if hasattr(self.process,'close'):self.process.close()
            else:KERNEL.CloseHandle(self.process._handle)
        if hasattr(self.host,'close'):self.host.close()
