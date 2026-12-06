"""Pre-loader protection during initialization, preparation and suspended return."""
import ctypes as C
import json
import os
import subprocess
import sys
import time
import uuid
from agentdesktops import native
from agentdesktops.broker import ROOT
from agentdesktops.guardian import proxy
from agentdesktops.process_ref import ProcessRef
from agentdesktops.tests.mouse_observer import MouseObserver


def wait_read(path,timeout=18):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        try:return json.loads(path.read_text())
        except (OSError,ValueError):time.sleep(.03)
    raise TimeoutError(str(path))


def main(phases=None):
    receipts=[]
    desktops=native.Desktops(ROOT/'.tools/downloads/VirtualDesktopAccessor.dll')
    before=desktops.inspect()['current'];observer=MouseObserver()
    try:
        for bits in ('64','32'):
            for phase in phases or ('during-prepare','after-suspended-return','dll-create','tls-create'):
                folder=ROOT/'data/agentdesktops/acceptance/runs'/uuid.uuid4().hex;folder.mkdir()
                marker=folder/'initializer';parent=folder/'parent.json';child=folder/'child.json'
                vis=ROOT/f'bin/agentdesktops/visibility-probe{bits}.exe';tls=ROOT/f'bin/agentdesktops/tls-probe{bits}.exe'
                positive=phase.endswith('-create')
                command=[str(tls)] if positive else [str(vis),str(parent),str(tls),str(child),'--manual-child']
                env={**os.environ,'AGENTDESKTOPS_PROBE_MARKER':str(marker)}
                if positive:
                    env['AGENTDESKTOPS_PROBE_'+('DLL' if phase.startswith('dll') else 'TLS')+'_CHILD']=str(vis)
                    env['AGENTDESKTOPS_PROBE_CHILD_REPORT']=str(child)
                request={'command':command,'log':str(folder/'app.log'),'attachments':None,'hold_child':phase=='during-prepare','stale_mapping':phase=='pid-reuse'}
                (folder/'command.json').write_text(json.dumps(request))
                desktop=desktops.create('Collaudo inizializzazione '+bits+' '+phase)
                host=subprocess.Popen([sys.executable,'-m','agentdesktops.tests.fault_guardian',str(folder)],cwd=ROOT,env=env,
                    creationflags=subprocess.CREATE_NO_WINDOW,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                refs=[];guards=[];known={};hwnd=None
                try:
                    status=wait_read(folder/'status.json');assert not status.get('error'),status
                    for item in status['guards']:known[item['pid']]=item['token']
                    if positive:
                        wait_read(child)
                        deadline=time.monotonic()+8
                        while not marker.with_name(marker.name+'.main').exists() and time.monotonic()<deadline:time.sleep(.03)
                        for suffix in ('.dll','.tls','.main','.spawned'):assert marker.with_name(marker.name+suffix).exists(),(phase,suffix)
                        assert not marker.with_name(marker.name+'.denied').exists()
                    else:
                        wait_read(parent)
                    end=time.monotonic()+8
                    while time.monotonic()<end:
                        status=wait_read(folder/'status.json')
                        for item in status['guards']:known[item['pid']]=item['token']
                        for item in status['guards']:
                            for window in native.windows({item['pid']:item['token']}):
                                guard=proxy(item,ROOT);guards.append(guard)
                                try:desktops.move(window['hwnd'],desktop)
                                except (OSError,RuntimeError):
                                    guard.prepare_view(window['hwnd']);desktops.move(window['hwnd'],desktop)
                                guard.assigned(window['hwnd'],desktops,desktop)
                                if not hwnd:hwnd=window['hwnd']
                        if hwnd:break
                        time.sleep(.04)
                    assert hwnd,'No guarded fixture window'
                    if positive:
                        assert len(status['guards'])>=2,status
                    elif phase=='pid-reuse':
                        assert not status.get('error'),status
                    elif phase=='during-prepare':
                        # PostMessage lets the parent wait in CreateProcess while we stop the owner.
                        native.USER.PostMessageW(hwnd,0x8000+38,0,0)
                        held=wait_read(folder/'held.json');refs.append(ProcessRef(held['pid'],held['token']))
                        known[held['pid']]=held['token']
                        host.kill();host.wait(timeout=5)
                        refs[-1].wait(timeout=8)
                        assert not any(marker.parent.glob(marker.name+'.*')),'Child initializer ran before preparation'
                    else:
                        value=C.c_size_t()
                        assert native.USER.SendMessageTimeoutW(hwnd,0x8000+38,4,0,3,10000,C.byref(value)) and value.value==1
                        held=wait_read(parent);pid=held['held_child_pid'];token=native.creation_token(pid)
                        refs.append(ProcessRef(pid,token));known[pid]=token
                        assert not any(marker.parent.glob(marker.name+'.*')),'CREATE_SUSPENDED semantics lost'
                        host.kill();host.wait(timeout=5)
                        assert native.USER.SendMessageTimeoutW(hwnd,0x8000+39,0,0,3,2000,C.byref(value))
                        refs[-1].wait(timeout=8)
                        assert not any(marker.parent.glob(marker.name+'.*')),'Initializer ran after guardian death'
                    assert native.USER.IsWindow(hwnd),'Mother app lost'
                    assert desktops.inspect()['current']==before and desktops.navigation_calls==0
                    receipts.append({'bits':bits,'phase':phase,'passed':True,'navigation_calls':0,'mother_preserved':True})
                finally:
                    (folder/'stop').touch()
                    if host.poll() is None:host.wait(timeout=12)
                    # Explicit test cleanup: only these recorded test-process identities.
                    status=wait_read(folder/'status.json')
                    for item in status.get('guards',[]):known[item['pid']]=item['token']
                    for pid,token in known.items():
                        try:
                            ref=ProcessRef(pid,token)
                            if ref.poll() is None:ref.kill();ref.wait(timeout=5)
                            ref.close()
                        except (OSError,RuntimeError):pass
                    for guard in guards:guard.close()
                    for ref in refs:ref.close()
                    time.sleep(.15);desktops.remove_if_empty(desktop)
        assert observer.injected==observer.keyboard_injected==0
    finally:observer.close()
    name='guard-namespace' if phases else 'gate-faults'
    (ROOT/f'data/agentdesktops/acceptance/{name}.json').write_text(json.dumps(receipts,indent=2));print(json.dumps(receipts))


if __name__=='__main__':main()
