"""Guardian loss blocks children, retains window guards and allows explicit repair."""
import ctypes as C
import json
import time
import uuid
from agentdesktops import native
from agentdesktops.broker import Broker,ROOT
from agentdesktops.process_ref import ProcessRef
from agentdesktops.tests.mouse_observer import MouseObserver


def main():
    receipts=[]
    for bits in ('64','32'):
        broker=Broker(data_dir=ROOT/'data/agentdesktops/acceptance/runs'/uuid.uuid4().hex)
        activity='guardian-loss-'+uuid.uuid4().hex;job=None;observer=MouseObserver()
        before=broker.desktops.inspect()
        try:
            broker.dispatch({'operation':'launch','activity':activity,'label':'Collaudo guasto supervisore '+bits,
                'executable':str(ROOT/f'bin/agentdesktops/visibility-probe{bits}.exe'),
                'arguments':[str(broker.data/'parent.json'),str(ROOT/f'bin/agentdesktops/visibility-probe{bits}.exe'),str(broker.data/'child.json'),'--manual-child']})
            job=broker.jobs[activity];command={'activity':activity,'lease':job.lease};hwnd=job.selected
            old=job.process_trees[0].host_ref
            old.kill();old.wait(timeout=5)
            value=C.c_size_t()
            for _ in range(3):
                assert native.USER.SendMessageTimeoutW(hwnd,0x8000+38,0,0,3,2000,C.byref(value))
                assert value.value==0,'An unprotected child was allowed after guardian loss'
            assert not (broker.data/'child.json').exists()
            assert native.USER.IsWindow(hwnd)
            guard=job.launch_guards[next(iter(job.launch_guards))]
            assert guard.host.poll() is None and guard.config.enabled==1
            try:broker.dispatch({**command,'operation':'observe','capture':False})
            except RuntimeError:pass
            assert job.state=='paused'
            broker.dispatch({**command,'operation':'resume'})
            assert job.state=='running' and native.USER.IsWindow(hwnd)
            assert native.USER.SendMessageTimeoutW(hwnd,0x8000+38,0,0,3,10000,C.byref(value)) and value.value==1
            deadline=time.monotonic()+8
            while time.monotonic()<deadline:
                windows=broker.refresh(job)
                if len({w['pid'] for w in windows})==2:break
                time.sleep(.05)
            assert len({w['pid'] for w in windows})==2
            assert all(broker.desktops.window_desktop(w['hwnd'])==job.desktop for w in windows)
            assert broker.desktops.navigation_calls==0 and broker.desktops.inspect()['current']==before['current']
            assert observer.injected==observer.keyboard_injected==0
            receipts.append({'bits':bits,'passed':True,'blocked_children_after_guardian_loss':3,'window_guard_survived':True,
                'mother_app_preserved':True,'explicit_recovery':True,'child_after_recovery_guarded':True,'navigation_calls':0,'global_injected_input':0})
        finally:
            observer.close()
            if job:
                if activity in broker.jobs:broker.dispatch({'operation':'release','activity':activity,'lease':job.lease})
                for window in native.windows(job.processes,True):
                    native.USER.PostMessageW(window['hwnd'],16,0,0)
                time.sleep(.3);broker.desktops.remove_if_empty(job.desktop)
    (ROOT/'data/agentdesktops/acceptance/guardian-failure.json').write_text(json.dumps(receipts,indent=2));print(json.dumps(receipts))


if __name__=='__main__':main()
