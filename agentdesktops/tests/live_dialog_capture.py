import json
import time
import uuid
from agentdesktops import native
from agentdesktops.broker import Broker,ROOT


def main(runtime=ROOT):
    broker=Broker(root=runtime,data_dir=ROOT/'data/agentdesktops/acceptance/runs'/uuid.uuid4().hex)
    before=broker.desktops.inspect()['current'];foreground=native.USER.GetForegroundWindow();job=None
    try:
        activity='dialog-'+uuid.uuid4().hex
        broker.dispatch({'operation':'launch','activity':activity,'label':'Collaudo dialoghi e cattura',
            'executable':str(runtime/('runtime/guards' if (runtime/'release-layout.json').exists() else 'bin/agentdesktops')/'dialog-probe64.exe'),'arguments':[]})
        job=broker.jobs[activity];parent=job.selected
        def call(operation,**args):return broker.dispatch({'operation':operation,'activity':activity,'lease':job.lease,**args})
        state=call('observe',capture=False,include_text=True)
        assert not any('Set Value' in e.get('actions',[]) for e in state['accessibility']['elements']), 'Dialog fixture has no editable fields'
        button=next(e for e in state['accessibility']['elements'] if e.get('name')=='Show owned dialog')
        call('secondary_action',element_index=button['index'],observation_id=state['observation_id'],action='Invoke')
        deadline=time.monotonic()+8
        while True:
            state=call('observe',window=parent,include_related=True,include_text=True,capture_backend='wgc')
            if len(state['screenshots'])>=2:break
            if time.monotonic()>deadline:raise RuntimeError('Owned dialog was not exposed as a related frame')
            time.sleep(.1)
        dialog=next(w for w in state['windows'] if w['hwnd']!=parent and w.get('owner')==parent)
        assert all(w['pid'] in job.processes for w in state['windows'])
        assert len({s['id'] for s in state['screenshots']})==len(state['screenshots'])
        state=call('observe',window=dialog['hwnd'],capture=False,include_text=True)
        ok=next(e for e in state['accessibility']['elements'] if e.get('role')=='Button' and 'Invoke' in e.get('actions',[]))
        call('secondary_action',window=dialog['hwnd'],element_index=ok['index'],observation_id=state['observation_id'],action='Invoke')
        assert broker.desktops.inspect()['current']==before and native.USER.GetForegroundWindow()==foreground
        result={'passed':True,'related_frames':2,'distinct_frame_ids':True,'dialog_invoked_and_closed':True,'navigation_calls':broker.desktops.navigation_calls,'foreground_preserved':True}
        (ROOT/'data/agentdesktops/acceptance/dialog-live.json').write_text(json.dumps(result));print(json.dumps(result))
    finally:
        if job:
            windows=dict(job.owned_windows);tokens=dict(job.processes)
            try:call('release')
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
        broker.close()


if __name__=='__main__':main()
