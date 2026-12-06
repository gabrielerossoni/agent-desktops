"""Per-job supervisor independent of the broker's lifetime."""
import ctypes as C
from ctypes import wintypes as W
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid
from types import SimpleNamespace

from . import native
from .launch_guard import LaunchGuard, Config
from .process_tree import ProcessTree
from .state_io import atomic

K = native.KERNEL
native.signature(K, 'GetExitCodeProcess', W.BOOL, W.HANDLE, C.POINTER(W.DWORD))
native.signature(K, 'OpenFileMappingW', W.HANDLE, W.DWORD, W.BOOL, W.LPCWSTR)


from .process_ref import ProcessRef


def proxy(record, root):
    pid, token = record['pid'], record['token']
    native.require_identity(pid, token)
    guard = LaunchGuard.__new__(LaunchGuard)
    guard.root, guard.handles, guard.view, guard.config = Path(root), [], None, None
    guard.gate, guard.gate_exempt, guard.process_prepared = None, record.get('gate_exempt',False), True
    guard.closed, guard.owned_handle, guard.external = False, True, True
    guard.process = ProcessRef(pid, token)
    guard.host = ProcessRef(record['host'], record['host_token'])
    try:
        mapping = K.OpenFileMappingW(6, False, f'Local\\AgentDesktops.LaunchGuard.{pid}.{token}')
        if not mapping:raise C.WinError(C.get_last_error())
        guard.handles.append(mapping)
        guard.view = K.MapViewOfFile(mapping, 6, 0, 0, C.sizeof(Config))
        if not guard.view:raise C.WinError(C.get_last_error())
        guard.config = Config.from_address(guard.view)
        guard.cookie = record['cookie']
        if guard.config.cookie!=guard.cookie or guard.config.creation!=int(token) or not guard.config.enabled:
            raise RuntimeError('Guardian ownership changed')
        return guard
    except Exception:
        guard.close()
        raise


class Guardian:
    def __init__(self, root, directory, command=None, log_path=None, attachments=None, reconnect=False):
        self.root, self.directory = Path(root), Path(directory)
        self.seen, self.error, self.process = set(), None, None
        if not reconnect:
            self.directory.mkdir(parents=True, exist_ok=False)
            (self.directory/'command.json').write_text(json.dumps({'command':command,'log':str(log_path),'attachments':attachments}),encoding='utf-8')
            self.host = subprocess.Popen([sys.executable,str(self.root/'agentdesktops-mcp.py'),'--guardian',str(self.directory)],
                cwd=self.root,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
        deadline = time.monotonic()+18
        while True:
            try:
                status = json.loads((self.directory/'status.json').read_text(encoding='utf-8'))
                if status.get('ready'):break
            except (OSError,ValueError):pass
            if time.monotonic()>deadline:raise RuntimeError('Independent process guardian did not initialize')
            time.sleep(.04)
        native.require_identity(status['pid'],status['token'])
        self.host_ref = ProcessRef(status['pid'],status['token'])
        if status.get('error'):raise RuntimeError(status['error'])
        if status.get('root'):self.process=ProcessRef(status['root']['pid'],status['root']['token'])

    def drain(self):
        path=self.directory/'status.json'
        stat=path.stat();stamp=(stat.st_ino,stat.st_mtime_ns,stat.st_size)
        if stamp!=getattr(self,'_status_stamp',None):
            self._status=json.loads(path.read_text(encoding='utf-8'))
            self._status_stamp=stamp
        status=self._status
        self.error=status.get('error')
        if self.host_ref.poll() is not None and not status.get('stopped'):
            self.error='The independent process guardian exited unexpectedly'
        records=[]
        for item in status.get('guards',[]):
            identity=(item['pid'],item['token'])
            if identity in self.seen:continue
            try:
                guard=proxy(item,self.root)
            except (OSError,RuntimeError):
                try:native.require_identity(item['pid'],item['token']);alive=True
                except (OSError,RuntimeError):alive=False
                if alive:raise
                self.seen.add(identity)
                continue
            self.seen.add(identity)
            records.append((item['pid'],item['token'],guard))
        return records

    def close(self):
        if self.host_ref.poll() is None:(self.directory/'stop').touch()
        if K.WaitForSingleObject(self.host_ref._handle,10000)!=0:
            self.host_ref.kill()
            self.host_ref.wait(timeout=5)
        # A terminated guardian leaves its visibility hosts alive deliberately.
        # Explicit release is the point at which those may be detached.
        status=json.loads((self.directory/'status.json').read_text(encoding='utf-8'))
        for item in status.get('guards',[]):
            guard=None
            try:
                guard=proxy(item,self.root)
                if guard.config.owner_pid!=status['pid'] or str(guard.config.owner_creation)!=status['token']:
                    continue
                suffix=f'{item["pid"]}.{item["cookie"]}'
                event=K.OpenEventW(2,False,'Local\\AgentDesktops.GuardStop.'+suffix)
                if event:
                    try:K.SetEvent(event)
                    finally:K.CloseHandle(event)
                    guard.host.wait(timeout=8)
            except (OSError,RuntimeError):pass
            finally:
                if guard is not None:guard.close()
        self.disconnect()

    def disconnect(self):
        self.host_ref.close()
        if self.process:self.process.close()

    def retire(self):
        if self.host_ref.poll() is None:
            (self.directory/'retire').touch()
            try:self.host_ref.wait(timeout=8)
            except subprocess.TimeoutExpired:
                self.host_ref.kill();self.host_ref.wait(timeout=5)
        self.disconnect()


def main(directory):
    native.signature(K,'SetErrorMode',W.UINT,W.UINT)
    K.SetErrorMode(0x8003)  # Owned descendants inherit silent loader-error handling.
    directory=Path(directory)
    request=json.loads((directory/'command.json').read_text(encoding='utf-8'))
    status={'pid':os.getpid(),'token':native.creation_token(os.getpid()),'guards':[],'ready':False}
    tree=None
    def save():
        atomic(directory/'status.json',json.dumps(status))
    try:
        tree=ProcessTree(Path(__file__).resolve().parent.parent,request['command'],Path(request['log']),request.get('attachments'))
        if tree.process:status['root']={'pid':tree.process.pid,'token':native.creation_token(tree.process.pid)}
        status['ready']=True
        while not (directory/'stop').exists() and not (directory/'retire').exists():
            changed=False
            for pid,token,guard in tree.drain():
                status['guards'].append({'pid':pid,'token':token,'cookie':guard.cookie,'host':guard.host.pid,'host_token':native.creation_token(guard.host.pid),
                                        'gate_exempt':getattr(guard,'gate_exempt',False)})
                changed=True
            if tree.error:raise RuntimeError(tree.error)
            if changed or not (directory/'status.json').exists():save()
            time.sleep(.03)
    except Exception as error:
        status['ready'],status['error']=True,str(error)
    finally:
        if tree:
            tree.close()
            if (directory/'stop').exists():
                for guard in tree.guards.values():guard.close()
        status['stopped']=True
        save()
