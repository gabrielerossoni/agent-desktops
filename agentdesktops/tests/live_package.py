"""Actual portable interpreter/launcher, isolated install, crash recovery and removal."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import tomllib
import uuid
from agentdesktops import native
from agentdesktops.broker import ROOT


def main(source):
    source=Path(source).resolve()
    base=ROOT/'data/agentdesktops/acceptance/package-runs'/uuid.uuid4().hex
    installed=base/'installed';home=base/'home';config=home/'.codex/config.toml'
    config.parent.mkdir(parents=True)
    original='model = "preserve-model"\n[hooks]\ntrust = "preserve-trust"\n'
    config.write_text(original)
    env={**os.environ,'AGENTDESKTOPS_STATE_DIR':str(installed/'state'),
         'AGENTDESKTOPS_EXCHANGE_DIR':str(home/'Documents/Codex/.agentdesktops-exchange')}
    receipt={'passed':False};jobs=[];windows=[]
    def run(command,**kwargs):
        result=subprocess.run([str(x) for x in command],capture_output=True,text=True,encoding='utf-8',env=env,
            creationflags=subprocess.CREATE_NO_WINDOW,timeout=80,**kwargs)
        if result.returncode:raise RuntimeError(result.stderr or result.stdout or f'Command exited {result.returncode}')
        return result.stdout
    run([source/'AgentDesktops.exe','--manage','verify'])
    run([source/'AgentDesktops.exe','--manage','install','--root',installed,'--home',home])
    version=json.loads((installed/'active.json').read_text())['version']
    runtime=installed/'versions'/version
    launcher=installed/'AgentDesktops.exe'
    service=subprocess.Popen([str(launcher),'--service'],env=env,creationflags=subprocess.CREATE_NO_WINDOW,
        stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    def exchange(arguments):
        frames=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{}},
                {'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':'agent_desktop','arguments':arguments}}]
        text=run([launcher],input='\n'.join(json.dumps(f) for f in frames)+'\n')
        result=json.loads(text.splitlines()[-1])['result']
        if result.get('isError'):raise RuntimeError(result['structuredContent']['error'])
        return result
    primary_error=None
    try:
        result=exchange({'operation':'launch','activity':'package-input','label':'Collaudo runtime portabile',
            'executable':str(runtime/'runtime/protoinputmultiplex.exe'),
            'arguments':['probe','--automation','--native-controls-fixture','--report',str(base/'report.json')]})
        job=result['structuredContent']['job'];jobs.append(job);windows.extend(result['structuredContent']['windows'])
        command={'activity':job['activity'],'lease':job['lease']}
        for action in ({'operation':'click','x':260,'y':70},{'operation':'type','text':'Portable OK'},
                       {'operation':'observe'},{'operation':'pause'},{'operation':'observe'},{'operation':'resume'}):exchange({**command,**action})
        texts=json.loads((base/'report.json').read_text())['keyboard_focus_fixture']['edit_text']
        assert texts[1]=='Portable OK',texts
        exchange({**command,'operation':'release'});jobs.remove(job)
        result=exchange({'operation':'launch','activity':'package-crash','label':'Collaudo ripresa supervisore',
            'executable':str(runtime/'runtime/guards/visibility-probe64.exe'),
            'arguments':[str(base/'parent.json'),str(runtime/'runtime/guards/visibility-probe32.exe'),str(base/'child.json')]})
        job=result['structuredContent']['job'];jobs.append(job);windows.extend(result['structuredContent']['windows'])
        command={'activity':job['activity'],'lease':job['lease']}
        guardian=Path(job['guardians'][0]);before=json.loads((guardian/'status.json').read_text())
        # Identify only the daemon using this unique isolated runtime path.
        script="$r='"+str(runtime).replace("'","''")+"'; Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object {$_.CommandLine.Contains($r) -and $_.CommandLine.EndsWith('--daemon')} | Select-Object -ExpandProperty ProcessId | ConvertTo-Json -Compress"
        pid=json.loads(run(['powershell','-NoProfile','-Command',script]))
        assert isinstance(pid,int),pid
        token=native.creation_token(pid);handle=native.KERNEL.OpenProcess(1,False,pid)
        native.require_identity(pid,token)
        assert native.KERNEL.TerminateProcess(handle,1)
        native.KERNEL.CloseHandle(handle)
        time.sleep(2)
        result=exchange({**command,'operation':'observe','capture':False})['structuredContent']
        assert result['job']['state']=='paused'
        assert len({w['pid'] for w in result['windows']})==2,result
        after=json.loads((guardian/'status.json').read_text())
        assert before['pid']==after['pid'] and before['token']==after['token']
        windows.extend(result['windows'])
        exchange({**command,'operation':'resume'})
        exchange({**command,'operation':'release'});jobs.remove(job)
        assert all(native.USER.IsWindow(w['hwnd']) for w in windows)
        receipt.update(passed=True,portable_launcher=True,embedded_python=run([runtime/'python/python.exe','--version']).strip(),
            version=version,native_text=texts[1],broker_hard_crash_recovered=True,guardian_survived=True,late_x86_child_protected=True)
    except Exception as error:
        primary_error=error
        receipt.update(passed=False,error=repr(error))
        raise
    finally:
        for job in jobs:
            try:exchange({'operation':'release','activity':job['activity'],'lease':job['lease']})
            except Exception:pass
        desktops=native.Desktops(ROOT/'.tools/downloads/VirtualDesktopAccessor.dll')
        (installed/'state/keep.txt').write_text('preserve user state')
        try:run(['powershell','-NoProfile','-File',ROOT/'scripts/Uninstall.ps1','-InstallRoot',installed,'-ProfileHome',home])
        except Exception as cleanup_error:
            receipt.update(passed=False,cleanup_error=repr(cleanup_error))
            (ROOT/'data/agentdesktops/acceptance/package.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt))
            if primary_error is not None:raise primary_error from cleanup_error
            raise
        assert all(native.USER.IsWindow(w['hwnd']) for w in windows),'Uninstall closed a released application'
        status=json.loads((installed/'state/cleanup-status.json').read_text(encoding='utf-8-sig'))
        assert status['pending']>0,'Expected pinned DLL removal to be deferred'
        receipt['uninstall_preserved_open_apps']=True
        for window in {w['hwnd']:w for w in windows}.values():
            if native.USER.IsWindow(window['hwnd']) and native.window_pid(window['hwnd'])==window['pid']:
                native.USER.PostMessageW(window['hwnd'],16,0,0)
        deadline=time.monotonic()+15
        while time.monotonic()<deadline:
            status=json.loads((installed/'state/cleanup-status.json').read_text(encoding='utf-8-sig'))
            if status['finished']:break
            time.sleep(.5)
        assert status['finished'] and not status['preserved'],status
        assert not (installed/'AgentDesktops.exe').exists()
        assert not (installed/'versions').exists(),'Runtime files remain after apps closed'
        for item in desktops.inspect()['desktops']:
            if item['name'] in ('Collaudo runtime portabile','Collaudo ripresa supervisore'):desktops.remove_if_empty(item['id'])
        assert (installed/'state/keep.txt').read_text()=='preserve user state'
        assert tomllib.loads(config.read_text())==tomllib.loads(original)
        receipt.update(uninstall_runtime_removed=True,user_state_preserved=True,unrelated_settings_preserved=True)
        (ROOT/'data/agentdesktops/acceptance/package.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt))


def suite(source):
    """Run the actual packaged modules, leaving personal settings and desktops alone."""
    from agentdesktops.release import verify, digest
    source=Path(source).resolve()
    manifest=verify(source)
    if not __debug__ or not (source/'release-layout.json').is_file():
        raise RuntimeError('Use a verified extracted runtime with assertions enabled')
    evidence=ROOT/'data/agentdesktops/acceptance'/('suite-'+uuid.uuid4().hex)
    evidence.mkdir(parents=True)
    report={'version':manifest['version'],'manifest_sha256':digest(source/'release-manifest.json'),
            'windows_build':sys.getwindowsversion().build,'checks':{},'passed':False}
    env={**os.environ,'AGENTDESKTOPS_TEST_VISIT_DESKTOPS':'0','PYTHONUTF8':'1'}
    env.pop('PYTHONOPTIMIZE',None)
    for case in ('package','smoke','accessibility','dialog_capture','boundary','recovery',
                 'visibility','pointer','app_access','browser'):
        if case=='package':
            command=[sys.executable,'-m','agentdesktops.tests.live_package',str(source)]
        else:
            command=[str(source/'python/python.exe'),'-m','agentdesktops.tests.live_'+case]
            if case in ('pointer','app_access'):
                command.extend(['--runtime-root',str(source)])
        with (evidence/(case+'.log')).open('wb') as log:
            result=subprocess.run(command,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,
                                  creationflags=subprocess.CREATE_NO_WINDOW)
        report['checks'][case]=result.returncode==0
        print(case, 'passed' if result.returncode==0 else 'FAILED',flush=True)
        (evidence/'report.json').write_text(json.dumps(report,indent=2))
        if result.returncode:
            raise RuntimeError('Live check failed. Inspect '+str(evidence/(case+'.log')))
    if verify(source)!=manifest:
        raise RuntimeError('Runtime changed during qualification')
    report['passed']=True
    (evidence/'report.json').write_text(json.dumps(report,indent=2))
    print(evidence/'report.json')


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('--suite',action='store_true')
    options=parser.parse_args()
    (suite if options.suite else main)(options.source)
