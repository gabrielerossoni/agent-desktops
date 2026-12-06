"""Released windows survive; their desktop disappears after the app exits."""
import json
import time
import uuid
from agentdesktops.broker import Broker,ROOT
from agentdesktops.retired import RetiredDesktops
from agentdesktops import native

def main():
    broker=Broker(data_dir=ROOT/'data/agentdesktops/acceptance/runs'/uuid.uuid4().hex)
    before=broker.desktops.inspect()['current'];activity='retired-'+uuid.uuid4().hex;job=None
    try:
        broker.dispatch({'operation':'launch','activity':activity,'label':'Collaudo pulizia differita',
            'executable':str(broker.executable),'arguments':['probe','--automation','--native-controls-fixture','--report',str(broker.data/'fixture.json')]})
        job=broker.jobs[activity];hwnd=job.selected
        broker.dispatch({'operation':'release','activity':activity,'lease':job.lease})
        assert native.USER.IsWindow(hwnd);broker.desktops.number(job.desktop)
        cleanup=RetiredDesktops(broker.data,broker.desktops);cleanup.collect()
        broker.desktops.number(job.desktop)
        native.USER.PostMessageW(hwnd,16,0,0)
        deadline=time.monotonic()+10
        while time.monotonic()<deadline:
            cleanup.collect()
            if job.desktop not in cleanup.records:break
            time.sleep(.1)
        assert job.desktop not in cleanup.records
        assert not any(d['id']==job.desktop for d in broker.desktops.inspect()['desktops'])
        assert broker.desktops.inspect()['current']==before and broker.desktops.navigation_calls==0
        receipt={'passed':True,'open_app_preserved':True,'queue_restored':True,'removed_after_app_exit':True,'navigation_calls':0}
        (ROOT/'data/agentdesktops/acceptance/retired-live.json').write_text(json.dumps(receipt));print(json.dumps(receipt))
    finally:
        if job and native.USER.IsWindow(job.selected):native.USER.PostMessageW(job.selected,16,0,0)

if __name__=='__main__':main()
