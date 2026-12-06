"""Private creation tickets from the pre-loader DLL; no GUI or global input."""
import ctypes as C
from ctypes import wintypes as W
import subprocess
from . import native

K=native.KERNEL
native.signature(K,'OpenFileMappingW',W.HANDLE,W.DWORD,W.BOOL,W.LPCWSTR)
native.signature(K,'GetProcessMitigationPolicy',W.BOOL,W.HANDLE,C.c_int,C.c_void_p,C.c_size_t)


class Ticket(C.Structure):
    _pack_=1
    _fields_=[('state',C.c_int32),('pid',C.c_uint32),('tid',C.c_uint32),('reserved',C.c_uint32),
              ('creation',C.c_uint64),('result',C.c_uint32),('unused',C.c_uint32)]


class Gate(C.Structure):
    _pack_=1
    _fields_=[('magic',C.c_uint32),('version',C.c_uint32),('bytes',C.c_uint32),('ready',C.c_int32),('tickets',Ticket*32)]


def restricted_headless(handle):
    win32k,children=W.DWORD(),W.DWORD()
    # Actual kernel-enforced policy bits, never executable names/command flags.
    return bool(K.GetProcessMitigationPolicy(handle,4,C.byref(win32k),4) and win32k.value&1
        and K.GetProcessMitigationPolicy(handle,13,C.byref(children),4) and children.value&1)


def prepare(guard):
    if restricted_headless(int(guard.process._handle)):
        guard.gate_exempt=True
        guard.process_prepared=True
        return
    helper=guard.directory/('import-prepare'+guard.bits+'.exe')
    library=guard.directory/('process-gate'+guard.bits+'.dll')
    if not helper.is_file() or not library.is_file():raise RuntimeError('Build the pre-loader process gate before launching apps')
    result=subprocess.run([str(helper),str(guard.process.pid),str(library)],capture_output=True,timeout=10,
        creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:raise RuntimeError('Process import preparation was rejected: '+result.stderr.decode(errors='replace')[:500])
    guard.gate_exempt=False
    guard.process_prepared=True


class Channel:
    def __init__(self,pid,token):
        self.pid,self.token=pid,str(token)
        name=f'Local\\AgentDesktops.ProcessGate.{pid}.{token}'
        self.mapping=K.OpenFileMappingW(6,False,name)
        if not self.mapping:raise FileNotFoundError('The pre-loader process gate is not initialized yet')
        self.view=K.MapViewOfFile(self.mapping,6,0,0,C.sizeof(Gate))
        if not self.view:
            K.CloseHandle(self.mapping);raise C.WinError(C.get_last_error())
        self.gate=Gate.from_address(self.view)
        if self.gate.magic!=0x41445031 or self.gate.version!=1 or self.gate.bytes!=C.sizeof(Gate):
            self.close();raise RuntimeError('Invalid native process gate layout')

    def pending(self):
        native.require_identity(self.pid,self.token)
        return [(index,t.pid,t.tid,str(t.creation)) for index,t in enumerate(self.gate.tickets) if t.state==1]

    def acknowledge(self,index,pid,tid,token,prepared):
        native.require_identity(self.pid,self.token)
        t=self.gate.tickets[index]
        if t.state==1 and (t.pid,t.tid,str(t.creation))==(pid,tid,str(token)):
            t.result=0 if prepared else 1
            t.state=2 if prepared else 3

    def close(self):
        self.gate=None
        if self.view:K.UnmapViewOfFile(self.view);self.view=None
        if self.mapping:K.CloseHandle(self.mapping);self.mapping=None
