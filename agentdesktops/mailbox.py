"""Authenticated, at-most-once local transport where loopback is sandbox-blocked.

Only this fixed exchange directory is watched. Requests are claimed on disk before
dispatch; a broker crash never replays input. Clients must observe after a timeout.
"""
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import threading
import time
import ctypes as C
from ctypes import wintypes as W
from itertools import islice
from .native import KERNEL as K,signature as api

api(K,'FindFirstChangeNotificationW',W.HANDLE,W.LPCWSTR,W.BOOL,W.DWORD)
api(K,'FindNextChangeNotification',W.BOOL,W.HANDLE)
api(K,'FindCloseChangeNotification',W.BOOL,W.HANDLE)
api(K,'CreateEventW',W.HANDLE,C.c_void_p,W.BOOL,W.BOOL,W.LPCWSTR)
api(K,'SetEvent',W.BOOL,W.HANDLE)
api(K,'WaitForMultipleObjects',W.DWORD,W.DWORD,C.POINTER(W.HANDLE),W.BOOL,W.DWORD)


class DirectoryWake:
    def __init__(self,directory):
        self.change=K.FindFirstChangeNotificationW(str(directory.absolute()),False,0x19)
        self.stop=K.CreateEventW(None,True,False,None)
        self.work=K.CreateEventW(None,False,False,None)
        if self.change in (None,C.c_void_p(-1).value) or not self.stop or not self.work:
            error=C.WinError(C.get_last_error());self.close();raise error
        self.handles=(W.HANDLE*3)(self.stop,self.change,self.work)

    def wait(self):
        result=K.WaitForMultipleObjects(3,self.handles,False,30000)
        if result==0:return False
        if result==1 and not K.FindNextChangeNotification(self.change):raise C.WinError(C.get_last_error())
        if result not in (1,2,258):raise C.WinError(C.get_last_error())
        return True

    def close(self):
        if self.change and self.change!=C.c_void_p(-1).value:K.FindCloseChangeNotification(self.change)
        for handle in (self.stop,self.work):
            if handle:K.CloseHandle(handle)
        self.change=self.stop=self.work=None


def signature(secret, body):
    return hmac.new(secret, body.encode('utf-8'), hashlib.sha256).hexdigest()


class Mailbox:
    def __init__(self, directory, secret, dispatch):
        self.directory, self.secret, self.dispatch = Path(directory), secret, dispatch
        self.stopping = threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.slots = threading.BoundedSemaphore(4)
        self.inflight=set()
        self.lock=threading.Lock()
        self.watcher=None
        self.closed=False

    def start(self):
        self.directory.mkdir(parents=True, exist_ok=True)
        if self.directory.is_symlink() or self.directory.stat().st_file_attributes & 1024:
            raise RuntimeError('The chat exchange must be a real local directory')
        self.watcher=DirectoryWake(self.directory)
        self.thread.start()

    def process(self, path):
        claimed = path.with_suffix('.running')
        accepted=False
        try:
            if path.stat().st_size > 262144 or path.stat().st_file_attributes & 1024:
                return
            envelope = json.loads(path.read_text(encoding='utf-8'))
            body, mac = envelope['body'], envelope['mac']
            if not isinstance(body, str) or not isinstance(mac, str) or not hmac.compare_digest(signature(self.secret, body), mac):
                return
            payload = json.loads(body)
            if payload.get('nonce') != path.stem:
                return
            if path.with_suffix('.done').exists():
                path.unlink(missing_ok=True);return
            if not 0 <= time.time() - payload['time'] <= 80:
                return
            path.rename(claimed)  # Durable claim before any application action.
            accepted=True
            response = self.dispatch(payload['request'])
            body = json.dumps(response, ensure_ascii=False)
            temporary = path.with_suffix('.tmp')
            temporary.write_text(json.dumps({'body': body, 'mac': signature(self.secret, body)}), encoding='utf-8')
            temporary.replace(path.with_suffix('.response'))
            path.with_suffix('.done').touch()
            claimed.unlink(missing_ok=True)
        except (OSError, ValueError, KeyError, TypeError):
            pass
        finally:
            with self.lock:self.inflight.discard(path)
            self.slots.release()
            if not accepted:
                # This directory contains protocol envelopes only. Discard a
                # rejected envelope so its completion cannot create a busy loop.
                try:path.unlink(missing_ok=True)
                except OSError:pass
            if accepted or not path.exists():K.SetEvent(self.watcher.work)

    def run(self):
        cleanup_at=0
        while not self.stopping.is_set():
            if time.monotonic()>=cleanup_at:
                cleanup_at=time.monotonic()+30
                self.cleanup()
            for path in islice(self.directory.glob('*.request'),128):
                if not re.fullmatch(r'[a-f0-9]{32}\.request',path.name):continue
                with self.lock:
                    if path in self.inflight:continue
                    if not self.slots.acquire(blocking=False):break
                    self.inflight.add(path)
                threading.Thread(target=self.process,args=(path,),daemon=True).start()
            if not self.watcher.wait():break

    def cleanup(self):
        for path in islice(self.directory.glob('*'),1024):
            if re.fullmatch(r'[a-f0-9]{32}\.(request|response|running|done|tmp)',path.name):
                try:
                    if time.time()-path.stat().st_mtime>180:path.unlink(missing_ok=True)
                except OSError:continue

    def close(self):
        if self.closed:return
        self.closed=True
        self.stopping.set()
        if self.watcher is None:return
        K.SetEvent(self.watcher.stop)
        if self.thread.ident is not None:self.thread.join(timeout=3)
        if self.thread.is_alive():raise RuntimeError('The chat directory watcher did not stop')
        # Wait for the four in-flight requests before closing their broker.
        for _ in range(4):
            self.slots.acquire()
        self.watcher.close()
