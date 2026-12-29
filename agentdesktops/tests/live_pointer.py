"""Owned-pointer acceptance: no desktop navigation or global input."""
import argparse
import ctypes as C
from ctypes import wintypes as W
import json
from pathlib import Path
import time
import uuid
from agentdesktops import native
from agentdesktops.broker import Broker, ROOT
from agentdesktops.capture import capture
from agentdesktops.tests.mouse_observer import MouseObserver


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime-root',type=Path,required=True,help='Verified extracted runtime supplying native fixtures')
    runtime=parser.parse_args().runtime_root.resolve()
    from agentdesktops.release import verify
    verify(runtime)
    folder=ROOT/'data/agentdesktops/acceptance'/('pointer-'+uuid.uuid4().hex)
    folder.mkdir(parents=True)
    broker=Broker(root=runtime,data_dir=folder/'state',allow_navigation=False)
    mouse=MouseObserver();job=None
    initial_desktop=broker.desktops.dll.GetCurrentDesktopNumber()
    report={'passed':False,'navigation_calls':0,'input_counts':{}}
    def sample(phase):
        report['input_counts'][phase]={'mouse':mouse.injected,'keyboard':mouse.keyboard_injected}
    try:
        time.sleep(.5)
        sample('idle')
        launched=broker.dispatch({'operation':'launch','activity':'pointer-preview','label':'Anteprima puntatore virtuale',
            'executable':str(broker.executable),'arguments':['probe','--automation','--report',str(folder/'fixture.json')]})
        job=broker.jobs['pointer-preview']
        sample('launch')
        args={'activity':job.activity,'lease':job.lease}
        observed=broker.dispatch({**args,'operation':'observe','include_text':True})
        frame=observed['observation_id']
        window=job.selected
        broker.dispatch({**args,'operation':'click','window':window,'observation_id':frame,'x':260,'y':70})
        observed=broker.dispatch({**args,'operation':'observe'})
        broker.dispatch({**args,'operation':'type','window':window,'observation_id':observed['observation_id'],'text':'Pointer test'})
        sample('click_and_type')
        engine=job.engine
        state=json.loads(engine.tool('routing_state',{})['content'][0]['text'])
        settings=state['user_settings'][0]['settings']
        assert settings['shape']=='system' and not settings['follow_application'] and not settings['label']
        assert settings['color']==[22,139,255]
        deadline=time.monotonic()+5
        while True:
            try:
                if 'Pointer test' in json.dumps(json.loads((folder/'fixture.json').read_text(encoding='utf-8'))):break
            except (FileNotFoundError,json.JSONDecodeError):pass
            if time.monotonic()>=deadline:raise AssertionError('The fixture did not acknowledge the typed text')
            time.sleep(.1)
        samples=[]
        for name,x,y in [('text',260,70),('surface',360,200)]:
            observed=broker.dispatch({**args,'operation':'observe'})
            broker.dispatch({**args,'operation':'move','window':window,'observation_id':observed['observation_id'],'x':x,'y':y})
            time.sleep(.3)
            state=json.loads(engine.tool('routing_state',{})['content'][0]['text'])
            overlay=state['users'][0]['overlay']
            hwnd=overlay['hwnd']
            pid=native.window_pid(hwnd)
            assert pid in native.descendants({engine.process.pid:native.creation_token(engine.process.pid)}), 'Overlay is not owned by this engine'
            assert overlay['no_activate'] and overlay['click_through']
            assert overlay['visible'] and not overlay['rendered_label']
            (folder/(name+'.png')).write_bytes(capture(hwnd))
            samples.append({'name':name,'overlay':overlay})
            sample(name)
        broker.dispatch({**args,'operation':'pause'})
        broker.dispatch({**args,'operation':'resume'})
        assert json.loads(engine.tool('routing_state',{})['content'][0]['text'])['user_settings'][0]['settings']==settings
        assert broker.desktops.navigation_calls==0
        observed_desktop=broker.desktops.dll.GetCurrentDesktopNumber()
        sample('pause_resume')
        assert mouse.injected==0 and mouse.keyboard_injected==0,report['input_counts']
        report.update(passed=True,settings=settings,samples=samples,global_input_events=0,
                      user_navigation_observed=observed_desktop!=initial_desktop,keyboard_and_pause_resume='passed')
    finally:
        if job is not None:
            release_error=None
            try:broker.dispatch({'operation':'release','activity':job.activity,'lease':job.lease})
            except RuntimeError as error:release_error=error
            for hwnd in list(job.owned_windows):
                try:
                    job.require_target(broker.desktops,hwnd)
                    native.USER.PostMessageW(hwnd,0x10,0,0)
                except (OSError,RuntimeError):pass
            time.sleep(.5)
            if release_error is not None:
                broker.dispatch({'operation':'release','activity':job.activity,'lease':job.lease})
            broker.desktops.remove_if_empty(job.desktop)
        broker.close();mouse.close()
        sample('cleanup')
        if mouse.injected or mouse.keyboard_injected:report['passed']=False
        report['navigation_calls']=broker.desktops.navigation_calls
        (folder/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        print(json.dumps({'passed':report['passed'],'evidence':str(folder),'navigation_calls':report['navigation_calls']}))
    assert report['passed'],report['input_counts']


if __name__=='__main__':main()
