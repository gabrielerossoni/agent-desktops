"""A replaced, untitled app window stays in its job and remains observable."""
import ctypes as C
import json
import time
import uuid
from agentdesktops import native
from agentdesktops.broker import Broker,ROOT
from agentdesktops.tests.mouse_observer import MouseObserver


def main():
    broker=Broker(data_dir=ROOT/'data/agentdesktops/acceptance/runs'/uuid.uuid4().hex)
    activity='replacement-'+uuid.uuid4().hex;job=None;observer=MouseObserver()
    current=broker.desktops.inspect()['current']
    try:
        broker.dispatch({'operation':'launch','activity':activity,'label':'Collaudo sostituzione finestra',
            'executable':str(ROOT/'bin/agentdesktops/visibility-probe64.exe'),'arguments':[str(broker.data/'report.json')]})
        job=broker.jobs[activity];command={'activity':activity,'lease':job.lease}
        old=job.selected;value=C.c_size_t()
        assert native.USER.SendMessageTimeoutW(old,0x8000+40,0,0,3,2000,C.byref(value))
        replacement=value.value;assert replacement and replacement!=old
        result=broker.dispatch({**command,'operation':'observe','capture':False})
        windows=result['windows'];assert len(windows)==1 and windows[0]['hwnd']==replacement and windows[0]['title']==''
        assert broker.desktops.window_desktop(replacement)==job.desktop
        assert not broker.desktops.remove_if_empty(job.desktop),'Untitled window was treated as empty desktop'
        assert native.USER.GetPropW(replacement,'AgentDesktops.Guard.Assigned') in [g.cookie for g in job.launch_guards.values()]
        assert job.selected==replacement and job.state=='running'
        assert broker.desktops.inspect()['current']==current and broker.desktops.navigation_calls==0
        assert observer.injected==observer.keyboard_injected==0
        receipt={'passed':True,'untitled_replacement_assigned':True,'selection_recovered':True,'desktop_preserved':True,'navigation_calls':0}
    finally:
        if job:
            broker.dispatch({**command,'operation':'release'})
            for window in native.windows(job.processes):native.USER.PostMessageW(window['hwnd'],16,0,0)
            time.sleep(.3);broker.desktops.remove_if_empty(job.desktop)
        observer.close()
    (ROOT/'data/agentdesktops/acceptance/window-replacement.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt))


if __name__=='__main__':main()
