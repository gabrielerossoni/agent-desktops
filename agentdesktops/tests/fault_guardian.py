"""Test-only guardian with a deterministic hold before child preparation."""
import json
from pathlib import Path
import sys
import time
import ctypes as C
from ctypes import wintypes as W
from agentdesktops import guardian,process_gate,native

directory=Path(sys.argv[1])
request=json.loads((directory/'command.json').read_text())
stale_handles=[]
if request.get('stale_mapping'):
    original_start=guardian.LaunchGuard._start
    def start_with_old_namespace(guard,resume):
        token=int(native.creation_token(guard.process.pid));pid=guard.process.pid
        for name in (f'Local\\AgentDesktops.LaunchGuard.{pid}',f'Local\\AgentDesktops.LaunchGuard.{pid}.{token-1}'):
            mapping=native.KERNEL.CreateFileMappingW(C.c_void_p(-1),None,4,0,C.sizeof(guardian.Config),name)
            exists=C.get_last_error()==183
            view=native.KERNEL.MapViewOfFile(mapping,6,0,0,C.sizeof(guardian.Config))
            if not exists:
                config=guardian.Config.from_address(view)
                config.magic=0x41444732;config.pid=pid;config.creation=token-1;config.enabled=1
            stale_handles.append((mapping,view))
        return original_start(guard,resume)
    guardian.LaunchGuard._start=start_with_old_namespace
if request.get('hold_child'):
    original=process_gate.prepare
    def prepare(guard):
        native.signature(native.KERNEL,'QueryFullProcessImageNameW',W.BOOL,W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD))
        name=C.create_unicode_buffer(32768);size=W.DWORD(32768)
        native.KERNEL.QueryFullProcessImageNameW(guard.process._handle,0,name,C.byref(size))
        if Path(name.value).name.startswith('tls-probe'):
            guardian.atomic(directory/'held.json',json.dumps({'pid':guard.process.pid,'token':native.creation_token(guard.process.pid)}))
            time.sleep(8)
        return original(guard)
    process_gate.prepare=prepare
try:guardian.main(directory)
finally:
    for mapping,view in stale_handles:
        if view:native.KERNEL.UnmapViewOfFile(view)
        if mapping:native.KERNEL.CloseHandle(mapping)
