"""Verified per-user staging, client-neutral MCP activation and Codex registration."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import tomllib
import uuid

from scripts.register_codex import configure
from .state_io import atomic
from contextlib import contextmanager
from functools import wraps


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


@contextmanager
def management_lock(root):
    import msvcrt
    state=Path(root)/'state';state.mkdir(parents=True,exist_ok=True)
    with (state/'maintenance.lock').open('a+b') as handle:
        if handle.seek(0,2)==0:handle.write(b'0');handle.flush()
        handle.seek(0)
        try:msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:raise RuntimeError('Another installation or cleanup is running') from None
        try:yield
        finally:
            handle.seek(0);msvcrt.locking(handle.fileno(),msvcrt.LK_UNLCK,1)


def managed(function):
    @wraps(function)
    def locked(*args,**kwargs):
        root=kwargs['root'] if 'root' in kwargs else args[1] if function.__name__=='activate' else args[0]
        with management_lock(root):result=function(*args,**kwargs)
        if function.__name__=='activate' and kwargs.get('start',args[3] if len(args)>3 else False):
            subprocess.Popen([str(Path(root)/'AgentDesktops.exe'),'--service'],cwd=root,creationflags=subprocess.CREATE_NO_WINDOW,
                stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        return result
    return locked


def document(path, value):atomic(path,json.dumps(value,indent=2,ensure_ascii=False))


def recover_transaction(state):
    pending=Path(state)/'pending-update.json'
    if not pending.exists():return
    entries=json.loads(pending.read_text(encoding='utf-8'))
    conflicts=[]
    for item in reversed(entries):
        path=Path(item['path'])
        before=base64.b64decode(item['before']) if item['before'] is not None else None
        after=base64.b64decode(item['after']) if item['after'] is not None else None
        current=path.read_bytes() if path.exists() else None
        if current==before:continue
        if current!=after:
            conflicts.append(str(path));continue
        if before is None:path.unlink()
        else:atomic(path,before)
    if conflicts:raise RuntimeError('Interrupted update encountered user changes; preserved: '+', '.join(conflicts))
    pending.unlink()


def commit_files(state, updates, expected=None):
    recover_transaction(state)
    pending=Path(state)/'pending-update.json'
    expected=expected or {}
    for path,before in expected.items():
        if (path.read_bytes() if path.exists() else None)!=before:raise RuntimeError('A managed file changed since it was read; preserved')
    entries=[]
    for path,value in updates.items():
        before=expected[path] if path in expected else (path.read_bytes() if path.exists() else None)
        after=value if isinstance(value,bytes) or value is None else value.encode('utf-8')
        entries.append({'path':str(path),'before':base64.b64encode(before).decode() if before is not None else None,
                        'after':base64.b64encode(after).decode() if after is not None else None})
    document(pending,entries)
    try:
        for item in entries:
            path=Path(item['path'])
            before=base64.b64decode(item['before']) if item['before'] is not None else None
            if (path.read_bytes() if path.exists() else None)!=before:raise RuntimeError('A managed file changed during activation; preserved')
            if item['after'] is None:path.unlink(missing_ok=True)
            else:atomic(path,base64.b64decode(item['after']))
    except Exception:
        recover_transaction(state)
        raise
    pending.unlink()


def verify(source):
    source=Path(source).resolve()
    manifest=json.loads((source/'release-manifest.json').read_text(encoding='utf-8'))
    if not re.fullmatch(r'[a-z0-9][a-z0-9.-]{0,100}',manifest['version']) or '..' in manifest['version']:
        raise ValueError('Invalid release version')
    for relative, expected in manifest['files'].items():
        path=source/relative
        if (not relative or Path(relative).as_posix()!=relative or ':' in relative
                or Path(relative).anchor or '..' in Path(relative).parts
                or not path.resolve().is_relative_to(source) or path.is_symlink() or path.stat().st_file_attributes & 1024):
            raise RuntimeError('Invalid release path: '+relative)
        if digest(path)!=expected:raise RuntimeError('Release hash mismatch: '+relative)
    required={'AgentDesktops.exe','agentdesktops-mcp.py','python/python.exe','python/python314.dll',
              'runtime/protoinputmultiplex.exe','runtime/VirtualDesktopAccessor.dll','runtime/guards/guard64.dll',
              'agentdesktops/server.py','agentdesktops/release.py','sdk/client.mjs','skills/agent-desktops/SKILL.md'}
    version=re.match(r'(\d+)\.(\d+)\.',manifest['version'])
    if version and tuple(map(int,version.groups()))>=(0,3):
        required.update({'runtime/guards/agentdesktops-uia.exe','sdk/window-client.mjs','sdk/computer-driver.mjs'})
    if not required.issubset(manifest['files']):raise RuntimeError('Incomplete release manifest')
    return manifest


def table_region(text):
    headers=list(re.finditer(r'(?m)^\[[^\n]+\][^\n]*(?:\n|\Z)',text))
    for i,match in enumerate(headers):
        if re.fullmatch(r'\[mcp_servers\.agent-desktops\][ \t]*(?:#.*)?\r?\n?',match.group()):
            return match.start(),headers[i+1].start() if i+1<len(headers) else len(text)
    if tomllib.loads(text).get('mcp_servers',{}).get('agent-desktops') is not None:
        raise RuntimeError('Unusual AgentDesktops table needs inspection; no settings changed')
    return len(text),len(text)


def environment(root):return {**os.environ,'AGENTDESKTOPS_STATE_DIR':str(root/'state')}


def quiesce(root):
    jobs=root/'state/jobs.json'
    if jobs.exists() and json.loads(jobs.read_text(encoding='utf-8')):
        raise RuntimeError('Active or paused jobs exist. Release them before activation, rollback or uninstall; the update can remain staged.')
    (root/'state').mkdir(parents=True,exist_ok=True)
    (root/'state/service.stop').touch()
    # No connect()-fallback: stopping an absent broker must not start one.
    from multiprocessing.connection import Client
    secret=root/'state/broker.key'
    identity=hashlib.sha256(str((root/'state').resolve()).lower().encode()).hexdigest()[:20]
    if secret.exists():
        try:
            with Client(r'\\.\pipe\AgentDesktops-'+identity,family='AF_PIPE',authkey=secret.read_bytes()) as pipe:
                pipe.send_bytes(b'{"operation":"shutdown_if_idle"}')
                if not pipe.poll(8):raise RuntimeError('The installed broker did not stop')
                response=json.loads(pipe.recv_bytes(131072))
                if not response.get('ok'):raise RuntimeError(response.get('error','Maintenance was refused'))
            try:
                with Client(r'\\.\pipe\AgentDesktops-'+identity,family='AF_PIPE',authkey=secret.read_bytes()):pass
            except (FileNotFoundError,ConnectionError,EOFError):pass
        except FileNotFoundError:pass
    status=root/'state/service.json'
    if status.exists():
        from . import native
        service=json.loads(status.read_text())
        deadline=time.monotonic()+8
        while time.monotonic()<deadline:
            try:native.require_identity(service['pid'],service['token'])
            except (OSError,RuntimeError):break
            time.sleep(.1)
        else:raise RuntimeError('The background service did not stop; activation was not changed')


def startup(root, home, enabled, validate_only=False):
    # Only the current real profile owns Windows Startup. Tests use an isolated home.
    if home.resolve()!=Path.home().resolve():return
    folder=Path(os.environ['APPDATA'])/'Microsoft/Windows/Start Menu/Programs/Startup'
    shortcut=folder/'AgentDesktops.lnk'
    quote=lambda value:"'"+str(value).replace("'","''")+"'"
    if enabled:
        script="$w=New-Object -ComObject WScript.Shell; if(Test-Path -LiteralPath "+quote(shortcut)+"){$s=$w.CreateShortcut("+quote(shortcut)+");if($s.TargetPath -ne "+quote(root/'AgentDesktops.exe')+" -or $s.Arguments -ne '--service'){throw 'Unowned or user-modified Startup shortcut; preserved'};exit 0};"
        if not validate_only:script+="$s=$w.CreateShortcut("+quote(shortcut)+"); $s.TargetPath="+quote(root/'AgentDesktops.exe')+"; $s.Arguments='--service'; $s.WindowStyle=7; $s.Save()"
    else:
        script="if(Test-Path -LiteralPath "+quote(shortcut)+"){$w=New-Object -ComObject WScript.Shell;$s=$w.CreateShortcut("+quote(shortcut)+");if($s.TargetPath -ne "+quote(root/'AgentDesktops.exe')+" -or $s.Arguments -ne '--service'){throw 'Startup shortcut was changed; preserved'};"
        if not validate_only:script+="Remove-Item -LiteralPath "+quote(shortcut)+";"
        script+='}'
    subprocess.run(['powershell','-NoProfile','-NonInteractive','-Command',script],check=True,creationflags=subprocess.CREATE_NO_WINDOW,stdout=subprocess.DEVNULL)


def stage(source, root):
    source,root=Path(source).resolve(),Path(root).resolve()
    manifest=verify(source)
    root.mkdir(parents=True,exist_ok=True)
    if root.is_symlink() or root.stat().st_file_attributes & 1024:raise RuntimeError('Installation root cannot be a link')
    destination=root/'versions'/manifest['version']
    if destination.exists():
        if verify(destination)!=manifest:raise RuntimeError('Same-version release contents differ; existing version was preserved')
    else:
        temporary=root/'versions'/('staging-'+uuid.uuid4().hex)
        temporary.mkdir(parents=True)
        for relative in [*manifest['files'],'release-manifest.json']:
            target=temporary/relative
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(source/relative,target)
        if verify(temporary)!=manifest:
            raise RuntimeError('Release changed during installation')
        temporary.rename(destination)
    return destination,manifest


def cleanup_plan(root):
    """Only exact, unmodified release files; unknown user files remain untouched."""
    files={}
    for version in (root/'versions').iterdir():
        if not version.is_dir() or version.is_symlink():continue
        manifest_path=version/'release-manifest.json'
        if not manifest_path.is_file():continue
        manifest=json.loads(manifest_path.read_text())
        for relative,expected in manifest['files'].items():
            path=version/relative
            if not path.resolve().is_relative_to(root):raise RuntimeError('Unsafe runtime cleanup path')
            files[str(path)]=expected
        files[str(manifest_path)]=digest(manifest_path)
        runtime=version/'sdk/runtime.json'
        if runtime.is_file():files[str(runtime)]=digest(runtime)
        for source in manifest['files']:
            if source.endswith('.py'):
                path=version/source
                for cached in (path.parent/'__pycache__').glob(path.stem+'.cpython-*.pyc'):
                    files[str(cached)]=digest(cached)
    for relative in ('AgentDesktops.exe','active.json'):
        path=root/relative
        if path.is_file():files[str(path)]=digest(path)
    journal_path=root/'installation.json'
    journal=json.loads(journal_path.read_text()) if journal_path.exists() else {}
    for relative in ('sdk/client.mjs','sdk/window-client.mjs','sdk/computer-driver.mjs'):
        path=root/relative
        if not path.is_file():continue
        expected=journal.get('sdk_hashes',{}).get(relative)
        if expected and digest(path)==expected:files[str(path)]=expected
        elif not expected and relative=='sdk/client.mjs' and path.read_text()=="export { connect } from '../versions/"+journal.get('version','')+"/sdk/client.mjs';\n":
            files[str(path)]=digest(path)
    return {'root':str(root),'files':files}


def stable_sdk_updates(root,destination,version,journal):
    updates={};before={};hashes={}
    for name,exports in (('client.mjs','connect, saveImages'),('window-client.mjs','createWindowClient'),('computer-driver.mjs','createComputerDriver')):
        relative='sdk/'+name;path=root/relative
        actual=path.read_bytes() if path.exists() else None
        expected=journal.get('sdk_hashes',{}).get(relative)
        legacy=("export { connect } from '../versions/"+journal.get('version','')+"/sdk/client.mjs';\n").encode()
        if actual is not None and not ((expected and hashlib.sha256(actual).hexdigest()==expected) or
                (not expected and name=='client.mjs' and actual==legacy)):
            raise RuntimeError('Stable SDK file was changed by the user; preserved: '+name)
        content=("export { "+exports+" } from '../versions/"+version+"/sdk/"+name+"';\n").encode() if (destination/relative).is_file() else None
        updates[path]=content;before[path]=actual
        if content is not None:hashes[relative]=hashlib.sha256(content).hexdigest()
    return updates,before,hashes


@managed
def activate(source, root, home, start=False, integration='codex'):
    root,home=Path(root).resolve(),Path(home).resolve()
    recover_transaction(root/'state')
    journal_path=root/'installation.json'
    current=json.loads(journal_path.read_text()) if journal_path.exists() else {}
    if integration not in ('codex','mcp'):raise ValueError('Unknown integration')
    if current and current.get('integration','codex')!=integration:
        raise RuntimeError('Installation integration differs; use the existing server or uninstall before changing integration')
    if integration=='mcp':return activate_mcp(source,root,home,start,current)
    destination,manifest=stage(source,root)
    config=home/'.codex/config.toml';skill=home/'.agents/skills/agent-desktops/SKILL.md'
    config_before=config.read_bytes() if config.exists() else None
    skill_before=skill.read_bytes() if skill.exists() else None
    text=config_before.decode('utf-8') if config_before is not None else ''
    expected={'command':str(root/'AgentDesktops.exe'),'args':[],'enabled':True,'tool_timeout_sec':75}
    updated=configure(text,expected)
    journal_path=root/'installation.json'
    journal=json.loads(journal_path.read_text()) if journal_path.exists() else None
    if journal:
        if tomllib.loads(text).get('mcp_servers',{}).get('agent-desktops')!=journal['expected']:
            raise RuntimeError('AgentDesktops registration was changed by the user; preserved')
        if skill_before is None or hashlib.sha256(skill_before).hexdigest()!=journal['skill_hash']:
            raise RuntimeError('Installed skill was changed by the user; preserved')
    else:
        start_index,end_index=table_region(text)
        journal={'previous_table':text[start_index:end_index],
                 'previous_skill':base64.b64encode(skill_before).decode() if skill_before is not None else None}
    sdk_journal=journal
    retired_journal=root/'state/installation-uninstalled.json'
    if not journal.get('version') and retired_journal.is_file():
        sdk_journal=json.loads(retired_journal.read_text())
    sdk_updates,sdk_before,sdk_hashes=stable_sdk_updates(root,destination,manifest['version'],sdk_journal)
    if start:startup(root,home,True,validate_only=True)
    quiesce(root)
    previous=json.loads((root/'active.json').read_text())['version'] if (root/'active.json').exists() else None
    source_skill=(destination/'skills/agent-desktops/SKILL.md').read_text(encoding='utf-8')
    installed_skill=source_skill.replace('__AGENTDESKTOPS_HOME__',root.as_posix()).encode('utf-8')
    # Backup the exact touched configuration privately, then compare before writing.
    backup=root/'state/config-backups'/uuid.uuid4().hex
    backup.mkdir(parents=True)
    atomic(backup/'config.toml',text)
    if (config.read_bytes() if config.exists() else None)!=config_before:raise RuntimeError('Codex settings changed during activation; retry')
    if not (root/'AgentDesktops.exe').exists():shutil.copy2(destination/'AgentDesktops.exe',root/'AgentDesktops.exe')
    exchange_id=hashlib.sha256(str((root/'state').resolve()).lower().encode()).hexdigest()[:20]
    runtime={'command':str(root/'AgentDesktops.exe'),'args':[],'stateDir':str(root/'state'),
             'exchangeDir':str(home/'Documents/Codex/.agentdesktops-exchange'/exchange_id),'cwd':str(destination)}
    journal.update(expected=expected,skill_hash=hashlib.sha256(installed_skill).hexdigest(),previous_version=previous,
                   version=manifest['version'],home=str(home),sdk_hashes=sdk_hashes)
    commit_files(root/'state',{
        destination/'sdk/runtime.json':json.dumps(runtime,indent=2),
        **sdk_updates,
        config:updated,skill:installed_skill,journal_path:json.dumps(journal,indent=2),
        root/'active.json':json.dumps({'version':manifest['version']})},expected={config:config_before,skill:skill_before,**sdk_before})
    if start:startup(root,home,True)
    return {'version':manifest['version'],'installed':str(root),'previous_version':previous,'unrelated_settings_preserved':True}


def activate_mcp(source, root, home, start, journal):
    """Called under activate's maintenance lock; never touches client settings."""
    destination,manifest=stage(source,root)
    sdk_journal=journal
    retired=root/'state/installation-uninstalled.json'
    if not journal and retired.is_file():sdk_journal=json.loads(retired.read_text())
    sdk_updates,sdk_before,sdk_hashes=stable_sdk_updates(root,destination,manifest['version'],sdk_journal)
    if start:startup(root,home,True,validate_only=True)
    quiesce(root)
    previous=json.loads((root/'active.json').read_text())['version'] if journal and (root/'active.json').exists() else None
    if not (root/'AgentDesktops.exe').exists():shutil.copy2(destination/'AgentDesktops.exe',root/'AgentDesktops.exe')
    runtime={'command':str(root/'AgentDesktops.exe'),'args':[],'stateDir':str(root/'state'),
             'exchangeDir':str(root/'state/exchange'),'cwd':str(destination)}
    journal={'integration':'mcp','previous_version':previous,'version':manifest['version'],
             'home':str(home),'sdk_hashes':sdk_hashes}
    commit_files(root/'state',{
        destination/'sdk/runtime.json':json.dumps(runtime,indent=2),**sdk_updates,
        root/'installation.json':json.dumps(journal,indent=2),
        root/'active.json':json.dumps({'version':manifest['version']})},expected=sdk_before)
    if start:startup(root,home,True)
    return {'version':manifest['version'],'installed':str(root),'previous_version':previous,
            'integration':'mcp','client_settings_changed':False,
            'mcpServers':{'agent-desktops':{'command':str(root/'AgentDesktops.exe'),'args':[]}}}


@managed
def uninstall(root, home):
    root,home=Path(root).resolve(),Path(home).resolve()
    recover_transaction(root/'state')
    journal=json.loads((root/'installation.json').read_text())
    config=home/'.codex/config.toml';skill=home/'.agents/skills/agent-desktops/SKILL.md'
    generic=journal.get('integration')=='mcp'
    config_before=config.read_bytes() if not generic and config.exists() else None
    text=config_before.decode('utf-8') if config_before is not None else ''
    skill_before=skill.read_bytes() if not generic and skill.exists() else None
    if not generic and (tomllib.loads(text).get('mcp_servers',{}).get('agent-desktops')!=journal['expected'] or skill_before is None or hashlib.sha256(skill_before).hexdigest()!=journal['skill_hash']):
        raise RuntimeError('Registration or skill was modified; no settings removed')
    startup(root,home,False,validate_only=True)
    quiesce(root)
    plan=cleanup_plan(root)
    script=Path(__file__).resolve().parent.parent/'CleanupRuntime.ps1'
    if not script.exists():script=Path(__file__).resolve().parent.parent/'scripts/CleanupRuntime.ps1'
    if script.exists():shutil.copy2(script,root/'state/CleanupRuntime.ps1')
    updates={root/'installation.json':None,root/'state/installation-uninstalled.json':json.dumps(journal,indent=2)}
    expected={}
    if not generic:
        a,b=table_region(text)
        updates.update({config:text[:a]+journal['previous_table']+text[b:],
            skill:base64.b64decode(journal['previous_skill']) if journal['previous_skill'] is not None else None})
        expected={config:config_before,skill:skill_before}
    commit_files(root/'state',updates,expected=expected)
    startup(root,home,False)
    document(root/'state/uninstalled.json',{'version':journal['version'],'data_preserved':True})
    document(root/'state/cleanup-plan.json',plan)
    return {'unregistered':True,'data_preserved':True,'runtime_cleanup':'Run Uninstall.ps1 after this process exits'}


def main(arguments=None):
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['verify','install','rollback','uninstall'])
    parser.add_argument('--source',type=Path,default=Path(__file__).resolve().parent.parent)
    parser.add_argument('--root',type=Path,default=Path(os.environ['LOCALAPPDATA'])/'AgentDesktops')
    parser.add_argument('--home',type=Path,default=Path.home())
    parser.add_argument('--start',action='store_true')
    parser.add_argument('--integration',choices=['codex','mcp'],default='codex',help='mcp activates only the runtime; no client configuration changes')
    args=parser.parse_args(arguments)
    if args.action=='verify':result={'verified':verify(args.source)['version']}
    elif args.action=='install':result=activate(args.source,args.root,args.home,args.start,args.integration)
    elif args.action=='rollback':
        journal=json.loads((args.root/'installation.json').read_text())
        if not journal['previous_version']:raise RuntimeError('No previous release is retained')
        result=activate(args.root/'versions'/journal['previous_version'],args.root,args.home,args.start,journal.get('integration','codex'))
    else:result=uninstall(args.root,args.home)
    print(json.dumps(result))


if __name__=='__main__':main()
