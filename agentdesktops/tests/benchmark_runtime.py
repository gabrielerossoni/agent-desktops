"""Repeatable background-only benchmark of the actual stdio/daemon/runtime."""
import ctypes as C
from ctypes import wintypes as W
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time
import uuid
from agentdesktops import native
from agentdesktops.broker import ROOT
from agentdesktops.glow import render_glow


class Memory(C.Structure):
    _fields_=[('size',W.DWORD),('faults',W.DWORD)]+[(n,C.c_size_t) for n in ('peak_working','working','peak_paged','paged','peak_nonpaged','nonpaged','pagefile','peak_pagefile','private')]


psapi=C.WinDLL('psapi',use_last_error=True)
native.signature(psapi,'GetProcessMemoryInfo',W.BOOL,W.HANDLE,C.POINTER(Memory),W.DWORD)


def sample():
    owners=native.descendants({os.getpid():native.creation_token(os.getpid())})
    result={}
    for pid,token in owners.items():
        handle=native.KERNEL.OpenProcess(0x1010,False,pid)
        if not handle:continue
        try:
            times=[W.FILETIME() for _ in range(4)];memory=Memory();memory.size=C.sizeof(memory)
            if not native.KERNEL.GetProcessTimes(handle,*(C.byref(t) for t in times)):continue
            if not psapi.GetProcessMemoryInfo(handle,C.byref(memory),memory.size):continue
            ticks=lambda t:(t.dwHighDateTime<<32)+t.dwLowDateTime
            result[(pid,token)]=(sum(ticks(t) for t in times[2:])/1e7,memory.private/1048576)
        finally:native.KERNEL.CloseHandle(handle)
    return result


def interval(seconds=8):
    before=sample();start=time.monotonic();time.sleep(seconds);after=sample();wall=time.monotonic()-start
    cpu=sum(value[0]-before[key][0] for key,value in after.items() if key in before)
    return {'seconds':round(wall,3),'processes':len(after),'cpu_core_pct':round(cpu/wall*100,3),
            'private_mib':round(sum(v[1] for v in after.values()),2)}


def main(output):
    folder=ROOT/'data/agentdesktops/acceptance/runs'/uuid.uuid4().hex;folder.mkdir()
    env={**os.environ,'AGENTDESKTOPS_STATE_DIR':str(folder),'AGENTDESKTOPS_EXCHANGE_DIR':str(folder/'exchange')}
    frontend=subprocess.Popen([sys.executable,str(ROOT/'agentdesktops-mcp.py')],cwd=ROOT,env=env,
        stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf-8',creationflags=subprocess.CREATE_NO_WINDOW)
    serial=0;jobs=[];receipt={};desktops=native.Desktops(ROOT/'.tools/downloads/VirtualDesktopAccessor.dll');current=desktops.inspect()['current']
    def request(method,params):
        nonlocal serial
        serial+=1;frontend.stdin.write(json.dumps({'jsonrpc':'2.0','id':serial,'method':method,'params':params})+'\n');frontend.stdin.flush()
        line=frontend.stdout.readline()
        if not line:raise RuntimeError('Benchmark frontend exited: '+frontend.stderr.read()[:500])
        response=json.loads(line)
        if 'error' in response:raise RuntimeError(str(response['error']))
        return response['result']
    def call(args):
        result=request('tools/call',{'name':'agent_desktop','arguments':args})
        if result.get('isError'):raise RuntimeError(result['structuredContent'].get('error'))
        return result['structuredContent']
    try:
        request('initialize',{});call({'operation':'list'});receipt['idle']=interval()
        launches=[]
        for index in range(2):
            start=time.perf_counter()
            result=call({'operation':'launch','activity':'benchmark-'+uuid.uuid4().hex,'label':'Collaudo prestazioni '+str(index+1),
                'executable':str(ROOT/'target/release/protoinputmultiplex.exe'),
                'arguments':['probe','--automation','--native-controls-fixture','--report',str(folder/f'report{index}.json')]})
            jobs.append(result['job']);launches.append(round((time.perf_counter()-start)*1000,2))
            if index==0:receipt['one_job_idle']=interval()
        receipt['two_jobs_idle']=interval();receipt['launch_ms']=launches
        latencies=[]
        for index,job in enumerate(jobs):
            command={'activity':job['activity'],'lease':job['lease']}
            call({**command,'operation':'click','x':260,'y':70})
            for _ in range(10):
                start=time.perf_counter();call({**command,'operation':'type','text':str(index)});latencies.append((time.perf_counter()-start)*1000)
            deadline=time.monotonic()+3
            while True:
                try:actual=json.loads((folder/f'report{index}.json').read_text())['keyboard_focus_fixture']['edit_text'][1]
                except (OSError,ValueError):actual=''
                if actual==str(index)*10 or time.monotonic()>deadline:break
                time.sleep(.02)
            assert actual==str(index)*10,actual
        receipt['input_ms']={'median':round(statistics.median(latencies),2),'p95':round(sorted(latencies)[18],2)}
        start=time.perf_counter()
        for _ in range(5):render_glow(1920,1080,65,(650,50,620,50,9),10)
        receipt['glow_ms']=round((time.perf_counter()-start)*200,2)
        assert desktops.inspect()['current']==current and desktops.navigation_calls==0
        receipt.update(passed=True,navigation_calls=0)
    finally:
        for job in jobs:
            call({'operation':'release','activity':job['activity'],'lease':job['lease']})
            for window in native.windows({int(p):t for p,t in job['processes'].items()},True):
                native.USER.PostMessageW(window['hwnd'],16,0,0)
            time.sleep(.25);desktops.remove_if_empty(job['desktop'])
        frontend.stdin.close();frontend.wait(timeout=10)
        subprocess.run([sys.executable,str(ROOT/'agentdesktops-mcp.py'),'--stop'],env=env,capture_output=True,
            creationflags=subprocess.CREATE_NO_WINDOW,timeout=15,check=True)
    Path(output).write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt))


if __name__=='__main__':main(sys.argv[1])
