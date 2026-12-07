"""Dedicated Chromium profiles; never relay a launch into an unowned personal profile."""
import hashlib
import json
import re
from pathlib import Path
from .state_io import atomic


def command_switch(argument):
    for prefix in ('--','-','/'):
        if argument.startswith(prefix):
            key,separator,value=argument[len(prefix):].partition('=')
            return key.lower(),value if separator else None
    return None,None


def chromium_arguments(arguments,state,activity,lease):
    values=[];result=[];index=0
    while index<len(arguments):
        value=arguments[index]
        key,provided=command_switch(value)
        if key=='user-data-dir' and provided is None:
            index+=1
            if index>=len(arguments):raise ValueError('Missing Chromium profile directory')
            values.append(arguments[index])
        elif key=='user-data-dir':values.append(provided)
        else:
            if key=='profile-directory':
                profile_name=provided if provided is not None else (arguments[index+1] if index+1<len(arguments) else '')
                if not re.fullmatch(r'[\w .-]{1,80}',profile_name) or profile_name in ('.','..'):
                    raise ValueError('Chromium profile-directory must be a name inside the dedicated root')
            result.append(value)
        index+=1
    if len(values)>1:raise ValueError('Duplicate Chromium profile directories are not supported')
    profile=Path(values[0]) if values else Path(state)/'browser-profiles'/lease
    if not profile.is_absolute() or not str(profile).strip():raise ValueError('Chromium profile must be an absolute dedicated directory')
    profile=profile.resolve()
    marker=profile/'.agentdesktops-profile.json'
    expected={'state':hashlib.sha256(str(Path(state).resolve()).lower().encode()).hexdigest(),'activity':activity,'lease':lease}
    if profile.exists():
        if not profile.is_dir():raise ValueError('Chromium profile is not a directory')
        if marker.is_file():
            if json.loads(marker.read_text(encoding='utf-8'))!=expected:raise PermissionError('Chromium profile belongs to another job or lease')
        elif any(profile.iterdir()):raise PermissionError('Existing unowned Chromium profile was refused; use a new dedicated directory')
    profile.mkdir(parents=True,exist_ok=True)
    if not marker.exists():atomic(marker,json.dumps(expected))
    for flag in ('--disable-backgrounding-occluded-windows','--disable-renderer-backgrounding','--no-first-run','--no-default-browser-check'):
        if flag not in result:result.append(flag)
    return ['--user-data-dir='+str(profile),*result]
