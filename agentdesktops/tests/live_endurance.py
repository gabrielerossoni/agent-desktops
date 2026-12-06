"""Two independent native jobs over two minutes, with verified editor focus."""
from concurrent.futures import ThreadPoolExecutor
import json
import time
import uuid
from agentdesktops import native
from agentdesktops.broker import Broker, ROOT
from agentdesktops.tests.mouse_observer import MouseObserver


def main():
    broker=Broker(data_dir=ROOT/'data/agentdesktops/acceptance/runs'/uuid.uuid4().hex)
    jobs=[]; observer=MouseObserver(); before=broker.desktops.inspect(); started=time.monotonic()
    receipt={'passed':False}
    try:
        for i in range(2):
            activity='endurance-'+uuid.uuid4().hex
            broker.dispatch({'operation':'launch','activity':activity,'label':'Collaudo prolungato '+str(i+1),'executable':str(broker.executable),
                'arguments':['probe','--automation','--native-controls-fixture','--report',str(broker.data/f'report{i}.json')]})
            jobs.append(broker.jobs[activity])
        def work(index):
            job=jobs[index]; command={'activity':job.activity,'lease':job.lease}; count=0
            broker.dispatch({**command,'operation':'click','x':260,'y':70})
            while time.monotonic()-started<120:
                broker.dispatch({**command,'operation':'type','text':str(index)})
                # Verify each delivery before continuing. Never loop blindly on
                # a full/disabled edit control and repeatedly trigger warnings.
                deadline=time.monotonic()+2
                while True:
                    try:texts=json.loads((broker.data/f'report{index}.json').read_text())['keyboard_focus_fixture']['edit_text']
                    except (OSError,ValueError):texts=['','']
                    if texts[1]==str(index)*(count+1):break
                    if time.monotonic()>deadline:raise AssertionError(('Input stopped changing the editor; test stopped',index,count,texts))
                    time.sleep(.04)
                if count%10==0:
                    broker.dispatch({**command,'operation':'observe'})
                    broker.dispatch({**command,'operation':'pause'})
                    broker.dispatch({**command,'operation':'observe'})
                    broker.dispatch({**command,'operation':'resume'})
                count+=1;time.sleep(.4)
            report=json.loads((broker.data/f'report{index}.json').read_text())
            texts=report['keyboard_focus_fixture']['edit_text']
            assert texts[1]==str(index)*count,(texts,count)
            return count
        with ThreadPoolExecutor(2) as pool:counts=list(pool.map(work,range(2)))
        assert broker.desktops.navigation_calls==0
        assert before['current']==broker.desktops.inspect()['current']
        assert observer.injected==observer.keyboard_injected==0
        receipt.update(passed=True,seconds=round(time.monotonic()-started,2),jobs=2,verified_actions=counts,navigation_calls=0,global_injected_input=0)
    finally:
        observer.close()
        for job in jobs:
            broker.dispatch({'operation':'release','activity':job.activity,'lease':job.lease})
            for hwnd in job.owned_windows:
                if native.USER.IsWindow(hwnd):native.USER.PostMessageW(hwnd,16,0,0)
            time.sleep(.2);broker.desktops.remove_if_empty(job.desktop)
        (ROOT/'data/agentdesktops/acceptance/endurance.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt))


if __name__=='__main__':main()
