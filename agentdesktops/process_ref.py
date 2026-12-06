"""Identity-checked process references for owned helper lifetimes."""
import ctypes as C
from ctypes import wintypes as W
import subprocess
from . import native

K=native.KERNEL
native.signature(K,'GetExitCodeProcess',W.BOOL,W.HANDLE,C.POINTER(W.DWORD))
native.signature(K,'TerminateProcess',W.BOOL,W.HANDLE,W.UINT)


class ProcessRef:
    def __init__(self,pid,token):
        native.require_identity(pid,token)
        self.pid,self.token=pid,str(token)
        self._handle=K.OpenProcess(0x101400,False,pid)
        if not self._handle:raise C.WinError(C.get_last_error())
        if self.poll() is not None:
            self.close();raise RuntimeError('The owned process has exited')

    def poll(self):
        if not self._handle:return 1
        if K.WaitForSingleObject(self._handle,0)==258:return None
        code=W.DWORD()
        if not K.GetExitCodeProcess(self._handle,C.byref(code)):return 1
        return code.value

    def wait(self,timeout=None):
        duration=0xffffffff if timeout is None else int(timeout*1000)
        if K.WaitForSingleObject(self._handle,duration)!=0:raise subprocess.TimeoutExpired('owned helper',timeout)
        return self.poll()

    def kill(self):
        native.require_identity(self.pid,self.token)
        handle=K.OpenProcess(1,False,self.pid)
        if not handle:raise C.WinError(C.get_last_error())
        try:
            if not K.TerminateProcess(handle,1):raise C.WinError(C.get_last_error())
        finally:K.CloseHandle(handle)

    def close(self):
        if self._handle:K.CloseHandle(self._handle);self._handle=None
