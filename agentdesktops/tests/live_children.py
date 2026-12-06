"""Late x64/x86 GUI children must be guarded before their first show."""
import json
import time
import uuid
from agentdesktops import native
from agentdesktops.broker import Broker, ROOT
from agentdesktops.tests.mouse_observer import MouseObserver


def main():
    receipts = []
    for bits in ('64', '32'):
        broker = Broker(data_dir=ROOT / 'data/agentdesktops/acceptance/runs' / uuid.uuid4().hex)
        activity = 'child-' + uuid.uuid4().hex
        job = None
        before = broker.desktops.inspect()
        observer = MouseObserver()
        try:
            result = broker.dispatch({'operation': 'launch', 'activity': activity, 'label': 'Collaudo processo figlio '+bits,
                'executable': str(ROOT/'bin/agentdesktops/visibility-probe64.exe'),
                'arguments': [str(broker.data/'parent.json'), str(ROOT/f'bin/agentdesktops/visibility-probe{bits}.exe'), str(broker.data/'child.json')]})
            job = broker.jobs[activity]
            deadline = time.monotonic()+12
            while time.monotonic()<deadline:
                windows = broker.refresh(job)
                if len({w['pid'] for w in windows}) == 2:
                    break
                time.sleep(.04)
            assert len({w['pid'] for w in windows}) == 2, (windows, [t.error for t in job.process_trees])
            time.sleep(.2)
            for name in ('parent', 'child'):
                assert json.loads((broker.data/(name+'.json')).read_text())['foreground_acquired_before_assignment']==0
            for window in windows:
                assert native.USER.GetPropW(window['hwnd'], 'AgentDesktops.Guard.BeforeShow')
                assert broker.desktops.window_desktop(window['hwnd']) == job.desktop
            assert broker.desktops.navigation_calls == 0
            assert broker.desktops.inspect()['current']==before['current']
            assert observer.injected==observer.keyboard_injected==0
            receipts.append({'bits':bits,'passed':True,'pre_execution_child_guard':True,'windows':len(windows),'navigation_calls':0,'global_injected_input':0})
        finally:
            observer.close()
            if job:
                if activity in broker.jobs:broker.dispatch({'operation':'release','activity':activity,'lease':job.lease})
                for hwnd in job.owned_windows:
                    if native.USER.IsWindow(hwnd):native.USER.PostMessageW(hwnd,16,0,0)
                time.sleep(.3)
                broker.desktops.remove_if_empty(job.desktop)
    (ROOT/'data/agentdesktops/acceptance/children.json').write_text(json.dumps(receipts,indent=2))
    print(json.dumps(receipts))


if __name__=='__main__':main()
