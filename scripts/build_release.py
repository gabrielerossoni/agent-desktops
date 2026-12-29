"""Build a hash-manifested portable archive from pinned, qualified components."""
import hashlib
from functools import cache
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import zipfile

ROOT=Path(__file__).resolve().parents[1]
NATIVE=Path(os.environ.get('AGENTDESKTOPS_BUILD_NATIVE',ROOT)).resolve()
PUBLIC_DOCS={'AGENTDESKTOPS.md','RELEASE.md','BUILD.md','RUNTIME_GAPS.md','PUBLICATION.md','RUNTIME_API.md','TRUST.md','DISCOVERY.md'}


@cache
def tracked_files(root):
    if not (root/'.git').exists():
        return None
    names=subprocess.check_output(['git','ls-files','-z'],cwd=root)
    return set(names.decode('utf-8').split('\0'))


def included(path,root=ROOT):
    path=Path(path);root=Path(root)
    if not path.is_file() or not path.resolve().is_relative_to(root.resolve()):return False
    relative=path.relative_to(root)
    if relative.parts[0] not in ('bin','.tools'):
        tracked=tracked_files(root)
        if tracked is not None and relative.as_posix() not in tracked:return False
        if path.suffix.lower() in {'.dll','.exe','.pdb','.obj','.lib','.a','.zip','.7z'}:return False
    for ancestor in (path,*path.parents):
        if ancestor==root:break
        if ancestor.is_symlink() or getattr(ancestor.stat(),'st_file_attributes',0)&1024:return False
    private={'__pycache__','.git','node_modules','.venv','browser-profiles','config-backups','data','state','target'}
    if any(part.lower() in private for part in relative.parts):
        # Native target binaries are explicitly selected, never traversed.
        return False
    name=path.name.lower()
    if name in ('runtime.json','.agentdesktops-profile.json') or (name.startswith('.env') and name!='.env.example'):return False
    return not (path.suffix.lower() in {'.key','.pem','.pfx','.p12','.db','.sqlite','.sqlite3','.log','.pyc','.tmp'} or '.sqlite-' in name)


def copy_public(source,destination,root=ROOT):
    for path in sorted(source.rglob('*')):
        if included(path,root):
            target=destination/path.relative_to(source);target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,target)


def dependency_notices(destination,tools):
    # Reuse the retained notice collector, without its upstream packaging CLI.
    spec=importlib.util.spec_from_file_location('portable_notices',ROOT/'scripts/package-portable.py')
    collector=importlib.util.module_from_spec(spec);spec.loader.exec_module(collector)
    env=os.environ.copy();env['CARGO_HOME']=str(tools/'cargo');env['RUSTUP_HOME']=str(tools/'rustup')
    metadata=json.loads(subprocess.check_output([str(tools/'cargo/bin/cargo.exe'),'metadata','--locked','--offline',
        '--format-version','1','--filter-platform','x86_64-pc-windows-gnu'],cwd=ROOT,env=env))
    records=[]
    for package in metadata['packages']:
        if package['source'] is None:continue
        label=package['name']+'-'+package['version'];target=destination/'rust'/label
        files=collector.copy_notices(Path(package['manifest_path']).parent,target)
        if not files and label=='ocrs-0.12.2':files=collector.copy_ocrs_license(ROOT/'crates/protoinputmultiplex/notices/ocrs-MIT.txt',target)
        supplement=ROOT/'packaging/licenses/rust'/label
        if not files and supplement.is_dir():files=collector.copy_notices(supplement,target)
        if not files:raise RuntimeError('Missing dependency license notices: '+label)
        records.append({'name':package['name'],'version':package['version'],'source':package['source'],'license':package['license'],'notices':files})
    collector.copy_notices(ROOT/'vendor/ProtoInput',destination/'ProtoInput')
    sysroot=Path(subprocess.check_output([str(tools/'cargo/bin/rustc.exe'),'--print','sysroot'],env=env,text=True).strip())
    if not collector.copy_notices(sysroot/'share/doc/rust/licenses',destination/'rust-toolchain'):raise RuntimeError('Missing Rust toolchain notices')
    (destination/'dependencies.json').write_text(json.dumps(records,indent=2),encoding='utf-8')
    compact_notices(destination)


def compact_notices(destination):
    # Keep install paths short; retain each original publisher/package path.
    index={};flat=destination/'licenses';flat.mkdir(exist_ok=True)
    for folder in ('rust','ProtoInput','rust-toolchain'):
        tree=destination/folder
        for path in sorted(tree.rglob('*')):
            if not path.is_file():continue
            data=path.read_bytes();output=flat/(hashlib.sha256(data).hexdigest()[:24]+'.txt')
            if output.exists() and output.read_bytes()!=data:raise RuntimeError('Notice identity collision')
            if not output.exists():output.write_bytes(data)
            index[path.relative_to(destination).as_posix()]=output.relative_to(destination).as_posix();path.unlink()
        for path in sorted(tree.rglob('*'),key=lambda p:len(p.parts),reverse=True):
            if path.is_dir():path.rmdir()
        tree.rmdir()
    (destination/'notice-index.json').write_text(json.dumps(index,indent=2),encoding='utf-8')


def archive_file(archive,path,name):
    info=zipfile.ZipInfo(str(name).replace('\\','/'),date_time=(2026,1,1,0,0,0))
    info.compress_type=zipfile.ZIP_DEFLATED
    info.create_system=3;info.external_attr=0o100644<<16
    archive.writestr(info,Path(path).read_bytes(),compresslevel=9)


def source_archive_files(root=ROOT):
    root=Path(root)
    files=[path for folder in ('crates','vendor','agentdesktops','scripts','skills','sdk','packaging','patches')
           for path in sorted((root/folder).rglob('*')) if included(path,root)]
    files.extend(root/name for name in ('Cargo.toml','Cargo.lock','README.md','README.upstream.md','UPSTREAM.json','SOURCE_FILES.sha256.json',
                 'agentdesktops-mcp.py','LICENSE','THIRD_PARTY_NOTICES.md','INSTALL.md','llms.txt','docs/BUILD.md')
                 if included(root/name,root))
    return files


def native_payload(root):
    guards=['agentdesktops-uia.exe','dialog-probe64.exe']
    guards.extend(pattern.format(bits) for bits in (32,64) for pattern in (
        'guard-host{}.exe','guard{}.dll','import-prepare{}.exe','process-gate{}.dll',
        'visibility-probe{}.exe','tls-probe{}.exe','initializer-probe{}.dll'))
    libraries=[pattern.format(bits) for bits in (32,64) for pattern in (
        'ProtoInputHooks{}.dll','ProtoInputIJ{}.exe','ProtoInputIJP{}.dll',
        'ProtoInputLoader{}.dll','protoinputmultiplex_cursor_observer{}.dll')]
    for folder, target, names in [('bin/agentdesktops','guards',guards),
                                  ('.tools/upstream-runtime/runtime','native',libraries)]:
        for name in names:
            path=root/folder/name
            if not included(path,root):
                raise RuntimeError('Missing or linked native component: '+name)
            yield path,Path(target)/name


def sign_components(destination):
    """Sign staged project binaries only. Never change vendor files or local builds."""
    script = r"""
    $ErrorActionPreference='Stop'
    Import-Module "$PSHOME\Modules\Microsoft.PowerShell.Security\Microsoft.PowerShell.Security.psd1"
    $id=$env:AGENTDESKTOPS_SIGNER
    if ($id -notmatch '^[a-fA-F0-9]{40}$') { throw 'Expected a certificate thumbprint' }
    $cert=Get-ChildItem -Path Cert:\CurrentUser\My,Cert:\LocalMachine\My |
        Where-Object { $_.Thumbprint -eq $id -and $_.HasPrivateKey -and $_.NotBefore -le (Get-Date) -and $_.NotAfter -gt (Get-Date) -and
            $_.EnhancedKeyUsageList.ObjectId -contains '1.3.6.1.5.5.7.3.3' } |
        Select-Object -First 1
    if (!$cert -or !$cert.Verify()) { throw 'Trusted code signing certificate unavailable' }
    $tsa=[uri]$env:AGENTDESKTOPS_TIMESTAMP_URL
    if (!$tsa.IsAbsoluteUri -or $tsa.Scheme -notin 'http','https') { throw 'Timestamp URL required' }
    $targets=@(Get-Item -LiteralPath 'AgentDesktops.exe','runtime/protoinputmultiplex.exe')
    $targets+=Get-ChildItem -LiteralPath 'runtime/guards' -File
    foreach ($file in $targets) {
        Set-AuthenticodeSignature -LiteralPath $file.FullName -Certificate $cert -HashAlgorithm SHA256 -TimestampServer $tsa.AbsoluteUri | Out-Null
        $check=Get-AuthenticodeSignature -LiteralPath $file.FullName
        if ($check.Status -ne 'Valid' -or $check.SignerCertificate.Thumbprint -ne $id -or !$check.TimeStamperCertificate) {
            throw "Invalid or untimestamped signature on $($file.Name)"
        }
    }
    """
    subprocess.run(['powershell','-NoProfile','-NonInteractive','-Command',script],
                   cwd=destination,check=True)


def main():
    own=[]
    for folder in ('agentdesktops','scripts','sdk','skills','docs','crates','vendor','packaging','patches'):
        own.extend(p for p in (ROOT/folder).rglob('*') if included(p)
                   and (folder!='docs' or p.name in PUBLIC_DOCS or p==ROOT/'docs/assets/banner.png' or p==ROOT/'docs/assets/skill-scan.svg' or p.parent==ROOT/'docs/security'))
    own.extend(ROOT/name for name in ('agentdesktops-mcp.py','INSTALL.md','llms.txt','README.md','README.upstream.md','UPSTREAM.json','SOURCE_FILES.sha256.json','Cargo.toml','Cargo.lock','LICENSE','THIRD_PARTY_NOTICES.md'))
    own=[p for p in own if p.is_file()]
    payload=list(native_payload(NATIVE))
    native_inputs=[path for path,_ in payload]
    native_inputs.extend(NATIVE/name for name in ('.tools/downloads/VirtualDesktopAccessor.dll','target/release/protoinputmultiplex.exe'))
    own=sorted(set(own))
    identity=hashlib.sha256(b''.join(p.relative_to(ROOT).as_posix().encode()+p.read_bytes() for p in own if p.is_file())).hexdigest()[:12]
    identity=hashlib.sha256((identity+''.join(p.relative_to(NATIVE).as_posix()+hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(native_inputs))).encode()).hexdigest()[:12]
    signer=os.environ.get('AGENTDESKTOPS_SIGNER')
    if signer:
        identity=hashlib.sha256((identity+signer.lower()).encode()).hexdigest()[:12]
    version='0.4.1-'+identity
    destination=ROOT/'dist'/('AgentDesktops-'+version)
    if destination.exists():raise RuntimeError('This source snapshot is already packaged; verify/use the existing artifact')
    destination.mkdir(parents=True)
    tools=Path(os.environ.get('AGENTDESKTOPS_BUILD_TOOLS',ROOT/'.tools')).resolve()
    compiler=next((tools/'llvm').glob('*/bin/x86_64-w64-mingw32-gcc.exe'))
    subprocess.run([str(compiler),'-O2','-s','-static','-mwindows','-municode','-Wl,--no-insert-timestamp',str(ROOT/'agentdesktops/native/launcher.c'),'-o',str(destination/'AgentDesktops.exe')],check=True)
    archive=tools/'downloads/python-3.14.10-embed-amd64.zip'
    if hashlib.sha256(archive.read_bytes()).hexdigest()!='90905e64a840557d8c1bc4f5b74db3d7ee85e3ffb217611cac1c7813acea4159':raise RuntimeError('Pinned Python archive mismatch')
    with zipfile.ZipFile(archive) as source:source.extractall(destination/'python')
    (destination/'python/python314._pth').write_text('python314.zip\n.\n..\n',encoding='utf-8')
    for folder in ('agentdesktops','sdk','skills/agent-desktops'):
        copy_public(ROOT/folder,destination/folder)
    (destination/'scripts').mkdir()
    for file in ('register_codex.py','build_release.py'):
        shutil.copy2(ROOT/'scripts'/file,destination/'scripts'/file)
    shutil.copy2(ROOT/'scripts/Get-McpConfig.ps1',destination/'Get-McpConfig.ps1')
    shutil.copy2(ROOT/'INSTALL.md',destination/'INSTALL.md')
    shutil.copy2(ROOT/'llms.txt',destination/'llms.txt')
    shutil.copy2(ROOT/'scripts/Uninstall.ps1',destination/'Uninstall.ps1')
    shutil.copy2(ROOT/'scripts/CleanupRuntime.ps1',destination/'CleanupRuntime.ps1')
    shutil.copy2(ROOT/'agentdesktops-mcp.py',destination/'agentdesktops-mcp.py')
    runtime=destination/'runtime';runtime.mkdir()
    shutil.copy2(NATIVE/'target/release/protoinputmultiplex.exe',runtime/'protoinputmultiplex.exe')
    shutil.copy2(NATIVE/'.tools/downloads/VirtualDesktopAccessor.dll',runtime/'VirtualDesktopAccessor.dll')
    for path,relative in payload:
        (runtime/relative).parent.mkdir(exist_ok=True)
        shutil.copy2(path,runtime/relative)
    if signer:sign_components(destination)
    notices=destination/'notices';notices.mkdir()
    for path in [*ROOT.glob('LICENSE*'),ROOT/'UPSTREAM.json',ROOT/'THIRD_PARTY_NOTICES.md',ROOT/'vendor/minhook-1.3.4/LICENSE.txt',ROOT/'packaging/native-dependencies.json']:
        if path.is_file():shutil.copy2(path,notices/(path.name if 'minhook' not in str(path) else 'MinHook-LICENSE.txt'))
    copy_public(ROOT/'agentdesktops/vendor',notices/'sources')
    shutil.copy2(ROOT/'vendor/Detours-4.0.1/LICENSE.md',notices/'Detours-LICENSE.md')
    dependency_notices(notices,tools)
    (destination/'release-layout.json').write_text(json.dumps({'version':version,'python':'3.14.10','platform':'windows-x64','qualified_windows':'11 25H2 26200.9711'}))
    (destination/'docs').mkdir()
    for name in sorted(PUBLIC_DOCS):
        if (ROOT/'docs'/name).is_file():shutil.copy2(ROOT/'docs'/name,destination/'docs'/name)
    copy_public(ROOT/'docs/security',destination/'docs/security')
    (destination/'docs/assets').mkdir(exist_ok=True)
    shutil.copy2(ROOT/'docs/assets/skill-scan.svg',destination/'docs/assets/skill-scan.svg')
    if (ROOT/'docs/assets/banner.png').is_file():
        (destination/'docs/assets').mkdir(exist_ok=True);shutil.copy2(ROOT/'docs/assets/banner.png',destination/'docs/assets/banner.png')
    # Corresponding source, without caches, profiles, credentials or Git metadata.
    with zipfile.ZipFile(destination/'corresponding-source.zip','w',zipfile.ZIP_DEFLATED) as source:
        for path in source_archive_files():archive_file(source,path,path.relative_to(ROOT))
    manifest={'schema':1,'version':version,'files':{p.relative_to(destination).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(destination.rglob('*')) if p.is_file()}}
    (destination/'release-manifest.json').write_text(json.dumps(manifest,indent=2))
    with zipfile.ZipFile(str(destination)+'.zip','w',zipfile.ZIP_DEFLATED) as output:
        for path in sorted(destination.rglob('*')):
            if path.is_file():archive_file(output,path,path.relative_to(destination))
    print(json.dumps({'version':version,'directory':str(destination),'archive':str(destination)+'.zip','files':len(manifest['files']),'archive_sha256':hashlib.sha256(Path(str(destination)+'.zip').read_bytes()).hexdigest()}))


if __name__=='__main__':main()
