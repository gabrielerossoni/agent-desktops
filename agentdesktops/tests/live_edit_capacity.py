"""Regression for repeated system warning sounds at an EDIT's visible width."""
import json
import time
import uuid
from agentdesktops import native
from agentdesktops.broker import Broker,ROOT


def main():
    broker=Broker(data_dir=ROOT/'data/agentdesktops/acceptance/runs'/uuid.uuid4().hex)
    activity='edit-capacity-'+uuid.uuid4().hex;job=None;receipt={'passed':False}
    try:
        broker.dispatch({'operation':'launch','activity':activity,'label':'Verifica limite campo di prova','executable':str(broker.executable),
            'arguments':['probe','--automation','--native-controls-fixture','--report',str(broker.data/'report.json')]})
        job=broker.jobs[activity];command={'activity':activity,'lease':job.lease}
        initial=json.loads((broker.data/'report.json').read_text())
        editor=initial['keyboard_focus_fixture']['edits'][1]
        assert native.USER.GetWindowLongPtrW(editor,-16)&0x80,'Unsafe old fixture: missing horizontal scroll. No text was sent.'
        marker='Campo di prova oltre diciotto caratteri: OK 0123456789'
        broker.dispatch({**command,'operation':'click','x':260,'y':70})
        broker.dispatch({**command,'operation':'type','text':marker})
        time.sleep(.15)
        report=json.loads((broker.data/'report.json').read_text())
        assert report['keyboard_focus_fixture']['edit_text'][1]==marker
        receipt.update(passed=True,characters=len(marker),auto_horizontal_scroll=True,text_fully_accepted=True,navigation_calls=broker.desktops.navigation_calls)
    finally:
        if job:
            broker.dispatch({'operation':'release','activity':activity,'lease':job.lease})
            for hwnd in job.owned_windows:
                if native.USER.IsWindow(hwnd):native.USER.PostMessageW(hwnd,16,0,0)
            time.sleep(.2);broker.desktops.remove_if_empty(job.desktop)
        (ROOT/'data/agentdesktops/acceptance/edit-capacity.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt))


if __name__=='__main__':main()
