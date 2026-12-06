"""Arm each descendant while Windows holds its process-creation debug event.

No input or desktop navigation is performed here. The debugger thread never takes
the broker job lock: it hands ownership records to the broker through a queue.
"""
import ctypes as C
from ctypes import wintypes as W
import queue
import subprocess
import threading
from types import SimpleNamespace

from . import native
from .launch_guard import LaunchGuard,initial_thread
from . import process_gate

K = native.KERNEL
native.signature(K, 'WaitForDebugEvent', W.BOOL, C.c_void_p, W.DWORD)
native.signature(K, 'ContinueDebugEvent', W.BOOL, W.DWORD, W.DWORD, W.DWORD)
native.signature(K, 'DebugSetProcessKillOnExit', W.BOOL, W.BOOL)
native.signature(K, 'DebugActiveProcessStop', W.BOOL, W.DWORD)
native.signature(K, 'DebugActiveProcess', W.BOOL, W.DWORD)
native.signature(K, 'TerminateProcess', W.BOOL, W.HANDLE, W.UINT)


class ProcessInfo(C.Structure):
    _fields_ = [('file', W.HANDLE), ('process', W.HANDLE), ('thread', W.HANDLE),
                ('base', C.c_void_p), ('debug_offset', W.DWORD), ('debug_size', W.DWORD),
                ('tls', C.c_void_p), ('start', C.c_void_p), ('image_name', C.c_void_p), ('unicode', W.WORD)]


class EventData(C.Union):
    _fields_ = [('create', ProcessInfo), ('raw', C.c_ubyte * 160), ('handle', W.HANDLE)]


class DebugEvent(C.Structure):
    _fields_ = [('code', W.DWORD), ('pid', W.DWORD), ('tid', W.DWORD), ('data', EventData)]


class ProcessTree:
    def __init__(self, root, command, log_path, attachments=None):
        self.root, self.command, self.log_path = root, command, log_path
        self.records = queue.Queue()
        self.ready, self.stopping = threading.Event(), threading.Event()
        self.error, self.process = None, None
        self.attachments = attachments or {}
        self.guards, self.tracked, self.breakpoints = {}, set(), set()
        self.thread = threading.Thread(target=self.run, name='AgentDesktops-process-tree', daemon=True)
        self.thread.start()
        if not self.ready.wait(15):
            self.stopping.set()
            self.thread.join(timeout=8)
            if self.process and self.process.poll() is None:
                self.process.terminate()
            raise RuntimeError('Process protection did not initialize')
        if self.error:
            if self.command:
                for guard in self.guards.values():guard.close()
            if self.process and self.process.poll() is None:
                self.process.terminate()
            raise RuntimeError(self.error)

    def run(self):
        try:
            if self.command:
                startup = subprocess.STARTUPINFO()
                startup.dwFlags, startup.wShowWindow = subprocess.STARTF_USESHOWWINDOW, 4
                with self.log_path.open('wb') as log:
                    self.process = subprocess.Popen(self.command, startupinfo=startup, stdin=subprocess.DEVNULL,
                    stdout=log, stderr=log, creationflags=1 | 4 | subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP)
                # Windows does not deliver the first debug event while the
                # explicit suspend count remains. Prepare imports before resume.
                guard=LaunchGuard(self.process,self.root,resume=False)
                process_gate.prepare(guard)
                self.guards[self.process.pid]=guard
                self.records.put((self.process.pid,native.creation_token(self.process.pid),guard))
                self.tracked.add(self.process.pid)
                guard.resume_initial()
            else:
                for pid, token in self.attachments.items():
                    native.require_identity(int(pid), token)
                    guard=LaunchGuard.attach(int(pid),str(token),self.root)
                    guard.gate_exempt=process_gate.restricted_headless(int(guard.process._handle))
                    if not guard.gate_exempt:
                        guard.gate=process_gate.Channel(int(pid),token)
                        if guard.gate.gate.ready!=1:raise RuntimeError('The retained app has no ready process gate; restart it before reuse')
                    guard.process_prepared=True
                    self.guards[int(pid)]=guard
                    self.records.put((int(pid),str(token),guard))
                    if not K.DebugActiveProcess(int(pid)):
                        raise C.WinError(C.get_last_error())
                    self.tracked.add(int(pid))
            K.DebugSetProcessKillOnExit(False)
            while not self.stopping.is_set():
                self.service_gates()
                event = DebugEvent()
                if not K.WaitForDebugEvent(C.byref(event), 100):
                    if C.get_last_error() == 121:
                        continue
                    raise C.WinError(C.get_last_error())
                status = 0x00010002  # DBG_CONTINUE
                try:
                    if event.code == 3:  # CREATE_PROCESS_DEBUG_EVENT, before user-mode execution.
                        info = event.data.create
                        self.tracked.add(event.pid)
                        try:
                            if event.pid not in self.guards:
                                guard = LaunchGuard(SimpleNamespace(pid=event.pid, _handle=info.process), self.root,resume=False)
                                process_gate.prepare(guard)
                                self.guards[event.pid] = guard
                                self.records.put((event.pid, native.creation_token(event.pid), guard))
                        except Exception:
                            # No application code in this new process has run. Fail closed.
                            K.TerminateProcess(info.process, 1)
                            raise
                        finally:
                            if info.file:
                                K.CloseHandle(info.file)
                    elif event.code == 5:
                        self.tracked.discard(event.pid)
                    elif event.code == 6 and event.data.handle:
                        K.CloseHandle(event.data.handle)
                    elif event.code == 1:
                        exception = int.from_bytes(bytes(event.data.raw[:4]), 'little')
                        if exception == 0x80000003 and event.pid not in self.breakpoints:
                            self.breakpoints.add(event.pid)
                        else:
                            status = 0x80010001  # Application/debugger-independent exception handling.
                finally:
                    K.ContinueDebugEvent(event.pid, event.tid, status)
                self.ready.set()
                if not self.tracked:
                    break
        except Exception as error:
            self.error = 'Process protection stopped: ' + str(error)
        finally:
            for pid in list(self.tracked):
                K.DebugActiveProcessStop(pid)
            self.ready.set()

    def service_gates(self):
        for pid,guard in list(self.guards.items()):
            if getattr(guard,'gate_exempt',False):continue
            try:native.require_identity(pid,str(guard.config.creation))
            except (OSError,RuntimeError):continue
            if guard.gate is None:
                try:guard.gate=process_gate.Channel(pid,guard.config.creation)
                except FileNotFoundError:continue
            for index,child,tid,token in guard.gate.pending():
                prepared=False
                try:
                    native.require_identity(child,token)
                    if child not in native.descendants({pid:str(guard.config.creation)}):
                        raise RuntimeError('The process ticket does not identify an owned descendant')
                    if child not in self.guards:
                        handle=K.OpenProcess(0x1FFFFF,False,child)
                        if not handle:raise C.WinError(C.get_last_error())
                        new_guard=LaunchGuard(SimpleNamespace(pid=child,_handle=handle),self.root,resume=False,owned_handle=True)
                        process_gate.prepare(new_guard)
                        self.guards[child]=new_guard
                        self.tracked.add(child)
                        self.records.put((child,token,new_guard))
                    prepared=True
                finally:
                    guard.gate.acknowledge(index,child,tid,token,prepared)

    def drain(self):
        records = []
        while True:
            try:
                records.append(self.records.get_nowait())
            except queue.Empty:
                return records

    def close(self):
        self.stopping.set()
        self.thread.join(timeout=8)
        if self.thread.is_alive():
            raise RuntimeError('The process guardian could not detach safely')
