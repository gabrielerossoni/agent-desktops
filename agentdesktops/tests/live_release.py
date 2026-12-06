"""Released application API calls must survive removal of Windows hook owners."""
import ctypes as C
import json
import time
import uuid
from agentdesktops import native
from agentdesktops.broker import Broker,ROOT


def main():
    receipts=[]
    for bits in ('64','32'):
        broker=Broker(data_dir=ROOT/'data/agentdesktops/acceptance/runs'/uuid.uuid4().hex)
        activity='release-'+uuid.uuid4().hex;job=None;report=broker.data/'report.json'
        try:
            broker.dispatch({'operation':'launch','activity':activity,'label':'Collaudo rilascio '+bits,
                'executable':str(ROOT/f'bin/agentdesktops/visibility-probe{bits}.exe'),'arguments':[str(report)]})
            job=broker.jobs[activity];hwnd=job.selected
            broker.dispatch({'operation':'release','activity':activity,'lease':job.lease})
            time.sleep(.15)
            result=C.c_size_t()
            for _ in range(10):
                assert native.USER.SendMessageTimeoutW(hwnd,0x8000+37,0,0,3,2000,C.byref(result))
                assert result.value==1
            assert native.USER.IsWindow(hwnd)
            assert json.loads(report.read_text())['detached_api_checks']==10
            receipts.append({'bits':bits,'passed':True,'post_release_api_checks':10,'app_preserved':True})
        finally:
            if job:
                if activity in broker.jobs:broker.dispatch({'operation':'release','activity':activity,'lease':job.lease})
                for hwnd in job.owned_windows:
                    if native.USER.IsWindow(hwnd):native.USER.PostMessageW(hwnd,16,0,0)
                time.sleep(.2);broker.desktops.remove_if_empty(job.desktop)
    (ROOT/'data/agentdesktops/acceptance/release.json').write_text(json.dumps(receipts,indent=2));print(json.dumps(receipts))


if __name__=='__main__':main()
