"""Controlled inactive Win32 fixture: UIA read/value action, stale rejection and no global effects."""
import json
import hashlib
import time
import uuid
from agentdesktops import native
from agentdesktops.broker import Broker,ROOT


def main(runtime=ROOT):
    broker=Broker(root=runtime,data_dir=ROOT/'data/agentdesktops/acceptance/runs'/uuid.uuid4().hex)
    before=broker.desktops.inspect()['current'];foreground=native.USER.GetForegroundWindow()
    activity='uia-'+uuid.uuid4().hex;job=None;windows=[]
    try:
        launch=broker.dispatch({'operation':'launch','activity':activity,'label':'Verifica accessibilità in background',
            'executable':str(broker.executable),'arguments':['probe','--automation','--native-controls-fixture','--report',str(broker.data/'fixture.json')]})
        job=broker.jobs[activity];windows=launch['windows']
        def call(operation,**args):return broker.dispatch({'operation':operation,'activity':activity,'lease':job.lease,**args})
        state=call('observe',capture=False,include_text=True)
        (broker.data/'uia-initial.json').write_text(json.dumps(state,indent=2),encoding='utf-8')
        elements=state['accessibility']['elements']
        edits=[e for e in elements if 'Set Value' in e.get('actions',[]) and e.get('role')=='Edit']
        assert edits,{'error':state.get('accessibility_error'),'roles':[e.get('role') for e in elements]}
        chosen=edits[0];value='AgentDesktops UIA — prova €'
        old_id=state['observation_id']
        captures={}
        for backend in ('printwindow','wgc'):
            frame=call('observe',capture_backend=backend)
            captures[backend]=frame['screenshots'][0]['quality']['sha256']
            assert not frame['screenshots'][0]['quality'].get('uniform'),backend+' returned a uniform fixture image'
        # A capture supersedes the earlier element observation, so acquire fresh indexes.
        state=call('observe',capture=False,include_text=True);old_id=state['observation_id']
        chosen=next(e for e in state['accessibility']['elements'] if e.get('role')=='Edit' and 'Set Value' in e.get('actions',[]))
        call('set_value',observation_id=old_id,element_index=chosen['index'],value=value)
        state=call('observe',capture=False,include_text=True)
        assert any(e.get('value')==value for e in state['accessibility']['elements'])
        for backend in ('printwindow','wgc'):
            frame=call('observe',capture_backend=backend)
            assert frame['screenshots'][0]['quality']['sha256']!=captures[backend],backend+' did not reflect the value change'
        try:call('set_value',observation_id=old_id,element_index=chosen['index'],value='must not run')
        except RuntimeError:pass
        else:raise AssertionError('Stale action was accepted')
        assert broker.desktops.inspect()['current']==before and broker.desktops.navigation_calls==0
        assert native.USER.GetForegroundWindow()==foreground,'Foreground changed during UIA activity'
        result={'passed':True,'nodes':len(elements),'value_verified':True,'stale_rejected':True,'navigation_calls':0,'foreground_preserved':True,'input_worker_started':job.engine is not None,'capture_backends':list(captures)}
        (ROOT/'data/agentdesktops/acceptance/uia-live.json').write_text(json.dumps(result));print(json.dumps(result))
    finally:
        if job:
            try:broker.dispatch({'operation':'release','activity':activity,'lease':job.lease})
            finally:
                for window in windows:
                    if native.USER.IsWindow(window['hwnd']):native.USER.PostMessageW(window['hwnd'],16,0,0)
                for _ in range(50):
                    broker.retired.collect()
                    if not broker.retired.records:break
                    time.sleep(.1)
        broker.close()


if __name__=='__main__':main()
