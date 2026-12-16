"""Read-only installed executable discovery. Packaged activation is never guessed."""
import os
from pathlib import Path
import winreg
from .policy import digest,is_gui,DENIED


def registered():
    result=[]
    for hive in (winreg.HKEY_CURRENT_USER,winreg.HKEY_LOCAL_MACHINE):
        for view in (winreg.KEY_WOW64_64KEY,winreg.KEY_WOW64_32KEY):
            try:parent=winreg.OpenKey(hive,r'Software\Microsoft\Windows\CurrentVersion\App Paths',0,winreg.KEY_READ|view)
            except OSError:continue
            with parent:
                for index in range(min(winreg.QueryInfoKey(parent)[0],512)):
                    try:
                        name=winreg.EnumKey(parent,index)
                        with winreg.OpenKey(parent,name) as child:value=winreg.QueryValueEx(child,'')[0]
                        if isinstance(value,str):result.append(Path(os.path.expandvars(value.strip('"'))))
                    except OSError:continue
    return result


def discover(policy):
    config=policy.configuration()
    allowed={str(Path(e['path']).resolve()).lower():e.get('sha256') for e in config['allow']}
    denied={str(Path(p).resolve()).lower() for p in config.get('deny',[])}
    result=[];seen=set()
    paths=[*registered(),*(Path(e['path']) for e in config['allow'])]
    for path in paths[:1024]:
        try:
            path=path.resolve(strict=True);identity=str(path).lower()
            all_gui=config.get('mode','reviewed')=='all_gui'
            if identity in seen or path.suffix.lower()!='.exe' or (not all_gui and path.name.lower() in DENIED) or not is_gui(path):continue
            seen.add(identity)
            approved=identity not in denied and (all_gui or (identity in allowed and digest(path)==allowed[identity]))
            result.append({'id':str(path),'displayName':path.stem,'allowed':approved,
                'launch_kind':'guarded-executable','windows':[]})
        except (OSError,ValueError):continue
    return sorted(result,key=lambda a:a['displayName'].lower())
