"""Local GUI app access modes, independent of native Codex approvals."""
import argparse
import ctypes as C
from ctypes import wintypes as W
import hashlib
import json
import os
from pathlib import Path
import struct
import time
from . import native
from .state_io import atomic
from .profiles import command_switch

DENIED={'cmd.exe','powershell.exe','pwsh.exe','conhost.exe','windowsterminal.exe','wt.exe','python.exe','pythonw.exe',
        'node.exe','wscript.exe','cscript.exe','mshta.exe','rundll32.exe','regsvr32.exe','taskmgr.exe','regedit.exe',
        'mmc.exe','consent.exe','credentialuibroker.exe','securityhealthhost.exe','securityhealthsystray.exe',
        'systemsettings.exe','explorer.exe','codex.exe','chatgpt.exe'}


def canonical(path):
    value=Path(path)
    if not value.is_absolute() or value.suffix.lower()!='.exe':raise ValueError('Provide an absolute .exe path; shell and packaged activation are unsupported')
    return value.resolve(strict=True)


def digest(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def is_gui(path):
    try:
        with Path(path).open('rb') as stream:
            head=stream.read(64)
            if head[:2]!=b'MZ':return False
            offset=struct.unpack_from('<I',head,60)[0]
            if offset>16_000_000:return False
            stream.seek(offset);header=stream.read(96)
            return (header[:4]==b'PE\0\0' and struct.unpack_from('<H',header,24)[0] in (0x10b,0x20b)
                    and struct.unpack_from('<H',header,92)[0]==2 and not (struct.unpack_from('<H',header,22)[0]&0x3000))
    except (OSError,ValueError,struct.error):return False


def process_security(pid,token):
    native.require_identity(pid,token)
    handle=native.KERNEL.OpenProcess(0x1000,False,pid)
    if not handle:raise C.WinError(C.get_last_error())
    advapi=C.WinDLL('advapi32',use_last_error=True)
    native.signature(advapi,'OpenProcessToken',W.BOOL,W.HANDLE,W.DWORD,C.POINTER(W.HANDLE))
    native.signature(advapi,'GetTokenInformation',W.BOOL,W.HANDLE,C.c_int,C.c_void_p,W.DWORD,C.POINTER(W.DWORD))
    native.signature(native.KERNEL,'QueryFullProcessImageNameW',W.BOOL,W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD))
    native.signature(native.KERNEL,'ProcessIdToSessionId',W.BOOL,W.DWORD,C.POINTER(W.DWORD))
    token_handle=W.HANDLE()
    try:
        path=C.create_unicode_buffer(32768);size=W.DWORD(len(path))
        if not native.KERNEL.QueryFullProcessImageNameW(handle,0,path,C.byref(size)):raise C.WinError(C.get_last_error())
        if not advapi.OpenProcessToken(handle,8,C.byref(token_handle)):raise C.WinError(C.get_last_error())
        flags=[]
        for kind in (20,26):
            value=W.DWORD();length=W.DWORD()
            if not advapi.GetTokenInformation(token_handle,kind,C.byref(value),C.sizeof(value),C.byref(length)):raise C.WinError(C.get_last_error())
            flags.append(bool(value.value))
        actual,ours=W.DWORD(),W.DWORD()
        if not native.KERNEL.ProcessIdToSessionId(pid,C.byref(actual)) or not native.KERNEL.ProcessIdToSessionId(os.getpid(),C.byref(ours)):raise C.WinError(C.get_last_error())
        native.require_identity(pid,token)
        return {'path':path.value,'elevated':flags[0],'ui_access':flags[1],'same_session':actual.value==ours.value}
    finally:
        if token_handle.value:native.KERNEL.CloseHandle(token_handle)
        native.KERNEL.CloseHandle(handle)


def running_instances(path):
    """Only process identities/image paths, never command lines or personal window contents."""
    wanted=str(path).lower();name=Path(path).name.lower();result=[]
    snapshot=native.KERNEL.CreateToolhelp32Snapshot(2,0)
    if snapshot==C.c_void_p(-1).value:raise C.WinError(C.get_last_error())
    entry=native.PROCESSENTRY();entry.size=C.sizeof(entry)
    native.signature(native.KERNEL,'QueryFullProcessImageNameW',W.BOOL,W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD))
    try:
        more=native.KERNEL.Process32FirstW(snapshot,C.byref(entry))
        while more:
            if entry.name.lower()==name:
                handle=native.KERNEL.OpenProcess(0x1000,False,entry.pid)
                if not handle:result.append(entry.pid)
                else:
                    try:
                        buffer=C.create_unicode_buffer(32768);size=W.DWORD(len(buffer))
                        if not native.KERNEL.QueryFullProcessImageNameW(handle,0,buffer,C.byref(size)) or buffer.value.lower()==wanted:result.append(entry.pid)
                    finally:native.KERNEL.CloseHandle(handle)
            more=native.KERNEL.Process32NextW(snapshot,C.byref(entry))
    finally:native.KERNEL.CloseHandle(snapshot)
    return result


class ApplicationPolicy:
    def __init__(self,state,fixtures=()):
        self.state=Path(state);self.path=self.state/'app-policy.json'
        self.fixtures={str(Path(p).resolve()).lower():value for p,value in fixtures.items()} if isinstance(fixtures,dict) else {}

    def configuration(self):
        if not self.path.exists():return {'schema':1,'allow':[],'deny':[]}
        data=json.loads(self.path.read_text(encoding='utf-8'))
        if data.get('schema')!=1 or not isinstance(data.get('allow'),list) or not isinstance(data.get('deny',[]),list):raise PermissionError('Invalid local application policy')
        if data.get('mode','reviewed') not in ('reviewed','all_gui'):raise PermissionError('Invalid local application policy mode')
        return data

    def audit(self,operation,path,decision):
        self.state.mkdir(parents=True,exist_ok=True)
        log=self.state/'policy-audit.jsonl'
        if log.exists() and log.stat().st_size>1_000_000:os.replace(log,self.state/'policy-audit.previous.jsonl')
        with log.open('a',encoding='utf-8') as output:
            output.write(json.dumps({'time':round(time.time(),3),'operation':operation,
                'app_id':hashlib.sha256(str(path).lower().encode()).hexdigest(),'decision':decision})+'\n')

    def authorize_launch(self,executable,arguments,*,_target=False):
        if not isinstance(executable,str) or not isinstance(arguments,list) or not all(isinstance(a,str) for a in arguments):raise ValueError('Supply an executable and string argument list')
        path=canonical(executable);name=path.name.lower();identity=str(path).lower()
        try:
            data=self.configuration()
            all_gui=data.get('mode','reviewed')=='all_gui'
            if not all_gui and name in DENIED:raise PermissionError('System, security, terminal and agent-host applications are denied in reviewed mode')
            switches=[command_switch(a) for a in arguments]
            if any(key in ('no-sandbox','disable-web-security','disable-gpu-sandbox','disable-seccomp-filter-sandbox','disable-setuid-sandbox') or
                    (key=='remote-debugging-address' and value not in ('127.0.0.1','::1','localhost')) for key,value in switches):
                raise PermissionError('Disabling application security protections is denied')
            if identity in {str(Path(p).resolve()).lower() for p in data.get('deny',[])}:raise PermissionError('Application explicitly denied by local policy')
            if identity in self.fixtures:
                if digest(path)!=self.fixtures[identity]:raise PermissionError('Trusted fixture changed; rebuild and qualify its recorded hash')
                if name=='protoinputmultiplex.exe' and not _target and arguments[:2]!=['probe','--automation']:raise PermissionError('Only the controlled GUI probe mode is allowed for this fixture')
            else:
                if not all_gui:
                    entry=next((e for e in data['allow'] if str(Path(e['path']).resolve()).lower()==identity),None)
                    if entry is None:raise PermissionError('Application has no local grant. Ask the user to approve this exact executable with the policy CLI')
                    if digest(path)!=entry.get('sha256'):raise PermissionError('Approved executable changed; a new local grant is required')
                if not is_gui(path):raise PermissionError('Only directly launched GUI executables are supported')
                if not _target and name not in ('brave.exe','chrome.exe','msedge.exe') and running_instances(path):
                    raise PermissionError('An existing instance could receive this launch. Personal instances are never reused; use a qualified independent launch or another app')
            self.audit('launch',path,'allow')
            return path
        except Exception:
            self.audit('launch',path,'deny');raise

    def authorize_target(self,pid,token):
        info=process_security(pid,token)
        if info['elevated'] or info['ui_access'] or not info['same_session']:raise PermissionError('Elevated, UIAccess or cross-session targets are denied')
        # A root-fixture grant also covers its already-owned process during observation.
        self.authorize_launch(info['path'],[],_target=True)


def grant(state,executable):
    path=canonical(str(executable))
    if path.name.lower() in DENIED or not is_gui(path):raise PermissionError('Only non-protected GUI executables can be granted')
    policy=ApplicationPolicy(state);data=policy.configuration()
    data['allow']=[e for e in data['allow'] if str(Path(e['path']).resolve()).lower()!=str(path).lower()]
    data['allow'].append({'path':str(path),'sha256':digest(path)})
    data['deny']=[p for p in data.get('deny',[]) if str(Path(p).resolve()).lower()!=str(path).lower()]
    policy.state.mkdir(parents=True,exist_ok=True);atomic(policy.path,json.dumps(data,indent=2))


def set_mode(state,mode):
    if mode not in ('reviewed','all_gui'):raise ValueError('Choose reviewed or all_gui')
    policy=ApplicationPolicy(state);data=policy.configuration();data['mode']=mode
    policy.state.mkdir(parents=True,exist_ok=True)
    atomic(policy.path,json.dumps(data,indent=2))


def main():
    parser=argparse.ArgumentParser(description='User-controlled local app policy. MCP cannot change the mode or grant apps.')
    parser.add_argument('--state-dir',type=Path,required=True);parser.add_argument('action',choices=['allow','deny','list','mode']);parser.add_argument('executable',nargs='?')
    args=parser.parse_args();policy=ApplicationPolicy(args.state_dir)
    if args.action=='allow':grant(args.state_dir,args.executable)
    elif args.action=='mode':set_mode(args.state_dir,args.executable)
    elif args.action=='deny':
        path=str(canonical(args.executable));data=policy.configuration();data.setdefault('deny',[]).append(path)
        policy.state.mkdir(parents=True,exist_ok=True);atomic(policy.path,json.dumps(data,indent=2))
    else:print(json.dumps(policy.configuration(),indent=2))


if __name__=='__main__':main()
