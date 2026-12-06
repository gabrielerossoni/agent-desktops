"""Remove only released job desktops, after their applications have exited."""
import json
from pathlib import Path
import threading
import time
from . import native
from .state_io import atomic


class RetiredDesktops:
    def __init__(self,data,desktops):
        self.path=Path(data)/'retired-desktops.json';self.desktops=desktops
        self.records=json.loads(self.path.read_text()) if self.path.exists() else {}
        self.lock=threading.RLock();self.next_check=0

    def save(self):atomic(self.path,json.dumps(self.records))

    def retain(self,job):
        with self.lock:
            self.records[job.desktop]={'label':job.label,'processes':dict(job.processes)}
            self.save()

    def forget(self,identity):
        with self.lock:
            if identity in self.records:del self.records[identity];self.save()

    def collect(self,active=()):
        with self.lock:
            if not self.records or time.monotonic()<self.next_check:return []
            self.next_check=time.monotonic()+2
            snapshot=self.desktops.inspect();known={d['id']:d for d in snapshot['desktops']};changed=False;removed=[]
            for identity,record in list(self.records.items()):
                if identity in active:continue
                desktop=known.get(identity)
                if desktop is None or desktop['name']!=record['label']:
                    del self.records[identity];changed=True;continue
                if desktop['number']==snapshot['current']:continue
                alive=False
                for pid,token in record['processes'].items():
                    try:native.require_identity(int(pid),token);alive=True;break
                    except (OSError,RuntimeError):pass
                if alive:continue
                if self.desktops.remove_if_empty(identity):
                    del self.records[identity];changed=True;removed.append(identity)
            if changed:self.save()
            return removed
