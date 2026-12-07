"""Bounded UI Automation worker. No global input or foreground fallback."""
import json
from pathlib import Path
import subprocess
from .observations import public_elements


def worker_path():
    root=Path(__file__).resolve().parent.parent
    return root/('runtime/guards' if (root/'release-layout.json').exists() else 'bin/agentdesktops')/'agentdesktops-uia.exe'


def request(payload):
    try:
        result=subprocess.run([str(worker_path())],
            input=json.dumps(payload,ensure_ascii=True).encode('utf-8'),stdout=subprocess.PIPE,stderr=subprocess.PIPE,
            timeout=10,creationflags=subprocess.CREATE_NO_WINDOW)
    except subprocess.TimeoutExpired as error:
        raise RuntimeError('UI Automation timed out; action delivery is uncertain. Observe before retrying.') from error
    except OSError as error:
        raise RuntimeError('UIA3 worker unavailable; run scripts/build-uia.ps1 or verify the installed release') from error
    if len(result.stdout)>2_000_000:raise RuntimeError('UI Automation exceeded its response budget')
    try:response=json.loads(result.stdout.decode('utf-8-sig'))
    except (ValueError,UnicodeError) as error:raise RuntimeError('UI Automation provider returned an invalid response') from error
    if result.returncode or response.get('error'):raise RuntimeError(str(response.get('error','UI Automation provider failed'))[:500])
    return response


def describe(snapshot):
    nodes=public_elements(snapshot.get('nodes',[]))
    lines=[]
    for node in nodes:
        line='  '*min(node.get('depth',0),12)+f"[{node['index']}] {node.get('role','Control')} {node.get('name','')}"
        if node.get('value') is not None:line+=' value='+str(node['value'])
        if node.get('actions'):line+=' actions='+', '.join(node['actions'])
        lines.append(line)
    result={'tree':'\n'.join(lines),'elements':nodes,'truncated':bool(snapshot.get('truncated'))}
    for key in ('document_text','selected_text'):
        if snapshot.get(key) and not any(node.get('is_password') for node in nodes):result[key]=snapshot[key][:16384]
    focused=[line for line,node in zip(lines,nodes) if node.get('focused')]
    if focused:result['focused_element']=focused[0]
    return result
