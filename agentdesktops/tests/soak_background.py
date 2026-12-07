"""Finite background qualification; owns all fixtures and leaves personal apps/input alone."""
import argparse
import ctypes as C
from ctypes import wintypes as W
import json
from pathlib import Path
import time
import uuid
from agentdesktops import native
from agentdesktops.broker import Broker,ROOT
from agentdesktops.tests.mouse_observer import MouseObserver


def handles():
    native.signature(native.KERNEL,'GetProcessHandleCount',W.BOOL,W.HANDLE,C.POINTER(W.DWORD))
    value=W.DWORD()
    if not native.KERNEL.GetProcessHandleCount(C.c_void_p(-1),C.byref(value)):raise C.WinError(C.get_last_error())
    return value.value


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--seconds',type=int,default=3600);args=parser.parse_args()
    if not 60<=args.seconds<=86400:raise ValueError('Duration must be between 60 seconds and one day')
    run=uuid.uuid4().hex;directory=ROOT/'data/agentdesktops/acceptance/soak'/run
    broker=Broker(data_dir=directory);observer=MouseObserver();jobs=[];started=time.monotonic();cycles=0
    result={'passed':False,'requested_seconds':args.seconds,'cycles':0,'navigation_calls':0}
    baseline=None;peak=0;last=started
    try:
        for index in range(2):
            activity='soak-'+run+'-'+str(index)
            broker.dispatch({'operation':'launch','activity':activity,'label':'Collaudo prolungato '+('A' if index==0 else 'B'),
                'executable':str(broker.executable),'arguments':['probe','--automation','--native-controls-fixture','--report',str(directory/('fixture-'+str(index)+'.json'))]})
            jobs.append(broker.jobs[activity])
        baseline=handles();peak=baseline
        while time.monotonic()-started<args.seconds:
            for index,job in enumerate(jobs):
                def call(operation,**extra):return broker.dispatch({'operation':operation,'activity':job.activity,'lease':job.lease,**extra})
                state=call('observe',capture=False,include_text=True)
                edit=next((e for e in (state.get('accessibility') or {}).get('elements',[]) if e.get('role')=='Edit' and 'Set Value' in e.get('actions',[])),None)
                if edit is None:
                    (directory/'failed-observation.json').write_text(json.dumps(state,indent=2),encoding='utf-8')
                    raise RuntimeError('Fixture editable element unavailable: '+json.dumps({'error':state.get('accessibility_error'),
                        'session':state.get('session'),'state':job.state,'roles':[e.get('role') for e in (state.get('accessibility') or {}).get('elements',[])]}))
                marker=('A' if index==0 else 'B')+str(cycles)
                call('set_value',observation_id=state['observation_id'],element_index=edit['index'],value=marker)
                state=call('observe',include_text=True,capture_backend='wgc' if cycles%10==0 else 'printwindow')
                assert any(e.get('value')==marker for e in state['accessibility']['elements']),'Cross-job or missing UIA update'
                assert not state['screenshots'][0]['quality'].get('uniform'),'Uniform fixture capture'
                if cycles%10==0:
                    # The stock Win32 EDIT has no Ctrl+A handler. Prepare it through
                    # its supported ValuePattern, then independently verify real typing.
                    left=min((e for e in state['accessibility']['elements'] if e.get('role')=='Edit' and 'Set Value' in e.get('actions',[])),key=lambda e:e['bounds']['x'])
                    call('set_value',observation_id=state['observation_id'],element_index=left['index'],value='')
                    fresh=call('observe',capture=False)
                    call('click',observation_id=fresh['observation_id'],x=70,y=70)
                    call('type',text='K'+marker)
                    typed=call('observe',capture=False,include_text=True)
                    if not any(e.get('value')=='K'+marker for e in typed['accessibility']['elements']):
                        (directory/'typed-observation.json').write_text(json.dumps(typed,indent=2),encoding='utf-8')
                    assert any(e.get('value')=='K'+marker for e in typed['accessibility']['elements']),'Virtual typing was not reflected in the real field'
                if cycles%30==0:
                    call('pause');call('observe',capture=False);call('resume')
            peak=max(peak,handles());cycles+=1
            assert observer.injected==0 and observer.keyboard_injected==0,'Unexpected global injected input'
            assert broker.desktops.navigation_calls==0,'Unexpected desktop navigation'
            if time.monotonic()-last>=60:
                status={'seconds':round(time.monotonic()-started),'cycles':cycles,'handles':handles(),'injected_mouse':observer.injected,'injected_keys':observer.keyboard_injected}
                (directory/'progress.json').write_text(json.dumps(status));print(json.dumps(status),flush=True);last=time.monotonic()
            time.sleep(2)
        final=handles()
        assert final<=baseline+64,{'baseline':baseline,'final':final,'peak':peak}
        result.update(passed=True,cycles=cycles,elapsed_seconds=round(time.monotonic()-started,2),
            initial_handles=baseline,final_handles=final,peak_handles=peak,
            injected_mouse=observer.injected,injected_keys=observer.keyboard_injected,physical_mouse_moves=observer.physical)
    except Exception as error:
        result.update(error=str(error),cycles=cycles,elapsed_seconds=round(time.monotonic()-started,2));raise
    finally:
        for job in jobs:
            windows=dict(job.owned_windows);tokens=dict(job.processes)
            try:broker.dispatch({'operation':'release','activity':job.activity,'lease':job.lease})
            finally:
                for hwnd,pid in windows.items():
                    try:
                        native.require_identity(pid,tokens[pid])
                        if native.window_pid(hwnd)==pid:native.USER.PostMessageW(hwnd,16,0,0)
                    except (OSError,RuntimeError):pass
        for _ in range(50):
            broker.retired.collect()
            if not broker.retired.records:break
            time.sleep(.1)
        result['remaining_owned_empty_desktops']=len(broker.retired.records)
        observer.close();broker.close()
        (directory/'result.json').write_text(json.dumps(result,indent=2));print(json.dumps({'result':result,'directory':str(directory)}),flush=True)


if __name__=='__main__':main()
