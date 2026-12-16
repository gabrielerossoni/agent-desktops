"""Qualify all_gui with an unlisted Win32 executable and an owned capture/input and cleanup."""
import argparse
import json
from pathlib import Path
import shutil
import time
import uuid

from agentdesktops import native
from agentdesktops.broker import Broker, ROOT
from agentdesktops.policy import set_mode
from agentdesktops.release import verify
from agentdesktops.server import rpc
from agentdesktops.tests.mouse_observer import MouseObserver


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime-root',type=Path,required=True)
    runtime=parser.parse_args().runtime_root.resolve();verify(runtime)
    folder=ROOT/'data/agentdesktops/acceptance'/('app-access-'+uuid.uuid4().hex)
    folder.mkdir(parents=True)
    app=folder/'unlisted-gui-app.exe'
    shutil.copy2(runtime/'runtime/guards/dialog-probe64.exe',app)
    broker=Broker(root=runtime,data_dir=folder/'state',allow_navigation=False)
    set_mode(broker.data,'all_gui')
    mouse=MouseObserver();job=None;report={'passed':False}
    try:
        assert broker.policy.configuration()['allow']==[]
        broker.dispatch({'operation':'launch','activity':'app-access-test','label':'Verifica accesso app','executable':str(app),'arguments':[]})
        job=broker.jobs['app-access-test']
        args={'activity':job.activity,'lease':job.lease}
        observed=broker.dispatch({**args,'operation':'observe','include_text':True})
        assert observed['capture']['content']
        broker.dispatch({**args,'operation':'click','window':job.selected,'observation_id':observed['observation_id'],'x':300,'y':210})
        broker.dispatch({**args,'operation':'pause'})
        broker.dispatch({**args,'operation':'resume'})
        observed=broker.dispatch({**args,'operation':'observe','include_text':True})
        failed=rpc({'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':'agent_desktop',
            'arguments':{'operation':'launch','activity':'unsupported-app','label':'Unsupported app','executable':str(folder/'missing.exe'),'arguments':[]}}},broker.dispatch)
        assert failed['result']['isError']
        assert failed['result']['structuredContent']['fallback']['requires_user_consent'] is True
        assert broker.desktops.navigation_calls==0 and mouse.injected==0 and mouse.keyboard_injected==0
        report.update(passed=True,unlisted_gui_without_grant=True,owned_input_and_capture=True,
                      consent_required_on_failure=True,agent_navigation_calls=0,global_input_events=0)
    finally:
        if job:
            try:broker.dispatch({'operation':'release','activity':job.activity,'lease':job.lease})
            finally:
                for hwnd in list(job.owned_windows):
                    try:
                        job.require_target(broker.desktops,hwnd);native.USER.PostMessageW(hwnd,16,0,0)
                    except (OSError,RuntimeError):pass
                for _ in range(30):
                    broker.retired.collect()
                    if not broker.retired.records:break
                    time.sleep(.1)
        broker.close();mouse.close()
        (folder/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        print(json.dumps({**report,'evidence':str(folder)}))


if __name__=='__main__':main()
