"""Build a hash-manifested portable archive from pinned, qualified components."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import zipfile

ROOT=Path(__file__).resolve().parents[1]
PUBLIC_DOCS={'AGENTDESKTOPS.md','RELEASE.md','BUILD.md','RUNTIME_GAPS.md','PUBLICATION.md'}


def archive_file(archive,path,name):
    info=zipfile.ZipInfo(str(name).replace('\\','/'),date_time=(2026,1,1,0,0,0))
    info.compress_type=zipfile.ZIP_DEFLATED
    info.create_system=3;info.external_attr=0o100644<<16
    archive.writestr(info,Path(path).read_bytes(),compresslevel=9)


def main():
    own=[]
    for folder in ('agentdesktops','scripts','sdk','skills','docs','crates','vendor','bin/agentdesktops','.tools/upstream-runtime/runtime'):
        own.extend(p for p in (ROOT/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts and '.git' not in p.parts and p.name!='runtime.json'
                   and (folder!='docs' or p.name in PUBLIC_DOCS or p==ROOT/'docs/assets/banner.png'))
    own.extend(ROOT/name for name in ('agentdesktops-mcp.py','README.md','README.upstream.md','UPSTREAM.json','SOURCE_FILES.sha256.json','Cargo.toml','Cargo.lock',
        '.tools/downloads/VirtualDesktopAccessor.dll','.tools/downloads/python-3.14.10-embed-amd64.zip','target/release/protoinputmultiplex.exe'))
    own=sorted(set(own))
    identity=hashlib.sha256(b''.join(p.relative_to(ROOT).as_posix().encode()+p.read_bytes() for p in own if p.is_file())).hexdigest()[:12]
    version='0.2.0-'+identity
    destination=ROOT/'dist'/('AgentDesktops-'+version)
    if destination.exists():raise RuntimeError('This source snapshot is already packaged; verify/use the existing artifact')
    destination.mkdir(parents=True)
    compiler=next((ROOT/'.tools/llvm').glob('*/bin/x86_64-w64-mingw32-gcc.exe'))
    subprocess.run([str(compiler),'-O2','-s','-static','-mwindows','-municode','-Wl,--no-insert-timestamp',str(ROOT/'agentdesktops/native/launcher.c'),'-o',str(destination/'AgentDesktops.exe')],check=True)
    archive=ROOT/'.tools/downloads/python-3.14.10-embed-amd64.zip'
    if hashlib.sha256(archive.read_bytes()).hexdigest()!='90905e64a840557d8c1bc4f5b74db3d7ee85e3ffb217611cac1c7813acea4159':raise RuntimeError('Pinned Python archive mismatch')
    with zipfile.ZipFile(archive) as source:source.extractall(destination/'python')
    (destination/'python/python314._pth').write_text('python314.zip\n.\n..\n',encoding='utf-8')
    for folder in ('agentdesktops','sdk','skills/agent-desktops'):
        shutil.copytree(ROOT/folder,destination/folder,ignore=shutil.ignore_patterns('__pycache__','runtime.json'))
    (destination/'scripts').mkdir()
    for file in ('register_codex.py','build_release.py'):
        shutil.copy2(ROOT/'scripts'/file,destination/'scripts'/file)
    shutil.copy2(ROOT/'scripts/Uninstall.ps1',destination/'Uninstall.ps1')
    shutil.copy2(ROOT/'scripts/CleanupRuntime.ps1',destination/'CleanupRuntime.ps1')
    shutil.copy2(ROOT/'agentdesktops-mcp.py',destination/'agentdesktops-mcp.py')
    runtime=destination/'runtime';runtime.mkdir()
    shutil.copy2(ROOT/'target/release/protoinputmultiplex.exe',runtime/'protoinputmultiplex.exe')
    shutil.copy2(ROOT/'.tools/downloads/VirtualDesktopAccessor.dll',runtime/'VirtualDesktopAccessor.dll')
    shutil.copytree(ROOT/'.tools/upstream-runtime/runtime',runtime/'native')
    shutil.copytree(ROOT/'bin/agentdesktops',runtime/'guards')
    notices=destination/'notices';notices.mkdir()
    for path in [*ROOT.glob('LICENSE*'),ROOT/'UPSTREAM.json',ROOT/'vendor/minhook-1.3.4/LICENSE.txt']:
        if path.is_file():shutil.copy2(path,notices/(path.name if 'minhook' not in str(path) else 'MinHook-LICENSE.txt'))
    shutil.copytree(ROOT/'agentdesktops/vendor',notices/'sources')
    shutil.copy2(ROOT/'vendor/Detours-4.0.1/LICENSE.md',notices/'Detours-LICENSE.md')
    (destination/'release-layout.json').write_text(json.dumps({'version':version,'python':'3.14.10','platform':'windows-x64','qualified_windows':'11 25H2 26200.9711'}))
    (destination/'docs').mkdir()
    for name in sorted(PUBLIC_DOCS):
        if (ROOT/'docs'/name).is_file():shutil.copy2(ROOT/'docs'/name,destination/'docs'/name)
    if (ROOT/'docs/assets/banner.png').is_file():
        (destination/'docs/assets').mkdir();shutil.copy2(ROOT/'docs/assets/banner.png',destination/'docs/assets/banner.png')
    # Corresponding source, without caches, profiles, credentials or Git metadata.
    with zipfile.ZipFile(destination/'corresponding-source.zip','w',zipfile.ZIP_DEFLATED) as source:
        for folder in ('crates','vendor','agentdesktops','scripts','skills','sdk'):
            for path in sorted((ROOT/folder).rglob('*')):
                if path.is_file() and not any(part in ('__pycache__','.git','target','node_modules') for part in path.parts) and path.name!='runtime.json':archive_file(source,path,path.relative_to(ROOT))
        for name in ('Cargo.toml','Cargo.lock','README.md','README.upstream.md','UPSTREAM.json','SOURCE_FILES.sha256.json'):
            if (ROOT/name).is_file():archive_file(source,ROOT/name,name)
    manifest={'schema':1,'version':version,'files':{p.relative_to(destination).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(destination.rglob('*')) if p.is_file()}}
    (destination/'release-manifest.json').write_text(json.dumps(manifest,indent=2))
    with zipfile.ZipFile(str(destination)+'.zip','w',zipfile.ZIP_DEFLATED) as output:
        for path in sorted(destination.rglob('*')):
            if path.is_file():archive_file(output,path,path.relative_to(destination))
    print(json.dumps({'version':version,'directory':str(destination),'archive':str(destination)+'.zip','files':len(manifest['files']),'archive_sha256':hashlib.sha256(Path(str(destination)+'.zip').read_bytes()).hexdigest()}))


if __name__=='__main__':main()
