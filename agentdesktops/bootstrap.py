"""Project-local native prerequisites. Verify immutable bytes before extraction/execution."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile
import urllib.request
import zipfile

ROOT=Path(__file__).resolve().parent.parent


def sha(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def fetch(asset,directory,cache=None):
    name=asset['name'];expected=asset['sha256']
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,100}',name) or not re.fullmatch('[a-f0-9]{64}',expected):raise ValueError('Invalid pinned asset')
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    for path in [directory/name,*([Path(cache)/name] if cache else [])]:
        if path.exists():
            if not path.is_file() or sha(path)!=expected:raise RuntimeError('Pinned asset hash mismatch: '+name)
            return path
    if not asset['url'].startswith('https://'):raise ValueError('Pinned downloads require HTTPS')
    target=directory/name
    temporary=target.with_name(name+'.part')
    if temporary.exists():raise RuntimeError('Unfinished download exists; inspect it first: '+temporary.name)
    try:
        with urllib.request.urlopen(urllib.request.Request(asset['url'],headers={'User-Agent':'AgentDesktops-source-bootstrap'}),timeout=60) as response, temporary.open('xb') as output:
            if not response.url.startswith('https://'):raise RuntimeError('Insecure download redirect refused')
            count=0
            while block:=response.read(1024*1024):
                count+=len(block)
                if count>300_000_000:raise RuntimeError('Download exceeded its size budget')
                output.write(block)
        if sha(temporary)!=expected:raise RuntimeError('Downloaded asset hash mismatch: '+name)
        os.replace(temporary,target)
        return target
    finally:
        if temporary.exists():temporary.unlink()


def extract_zip(archive,directory):
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True);base=directory.resolve()
    with zipfile.ZipFile(archive) as source:
        total=0
        for item in source.infolist():
            target=directory/item.filename
            total+=item.file_size
            if not target.resolve().is_relative_to(base) or stat.S_ISLNK(item.external_attr>>16) or total>8_000_000_000:
                raise ValueError('Unsafe ZIP entry or expanded size')
        for item in source.infolist():source.extract(item,directory)


def merge_tree(source,target):
    source,target=Path(source),Path(target);base=target.resolve();files=[]
    for path in source.rglob('*'):
        if path.is_symlink() or getattr(path.stat(),'st_file_attributes',0)&1024:raise ValueError('Linked native artifact refused')
        if not path.is_file():continue
        destination=target/path.relative_to(source)
        if not destination.resolve().is_relative_to(base):raise ValueError('Native artifact leaves its destination')
        if destination.exists() and (not destination.is_file() or sha(destination)!=sha(path)):
            raise RuntimeError('Existing modified native component preserved: '+destination.name)
        files.append((path,destination))
    for path,destination in files:
        if not destination.exists():destination.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,destination)


def run(command,log,env=None):
    with Path(log).open('ab') as output:
        result=subprocess.run([str(x) for x in command],stdout=output,stderr=subprocess.STDOUT,env=env,
            timeout=1800,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if result.returncode:raise RuntimeError('Bootstrap command failed; inspect '+Path(log).name)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tools-dir',type=Path,default=ROOT/'.tools')
    parser.add_argument('--cache-dir',type=Path)
    parser.add_argument('--skip-rust',action='store_true')
    parser.add_argument('--verify-downloads',action='store_true')
    args=parser.parse_args();tools=args.tools_dir.resolve()
    if not tools.is_relative_to(ROOT.resolve()) or tools==ROOT.resolve():raise ValueError('Tools must stay in a private subdirectory of this checkout')
    manifest=json.loads((ROOT/'packaging/native-dependencies.json').read_text(encoding='utf-8'))
    downloads=tools/'downloads';assets={}
    for item in manifest['assets']:
        assets[item['name']]=fetch(item,downloads,args.cache_dir)
        print(json.dumps({'asset':item['name'],'sha256_verified':True}),flush=True)
    if args.verify_downloads:return
    if os.name!='nt':raise RuntimeError('Native materialization requires Windows')
    tools.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='bootstrap-',dir=tools) as temporary:
        stage=Path(temporary)
        assert stage.resolve().is_relative_to(tools)
        extract_zip(assets['llvm-mingw.zip'],stage/'llvm');merge_tree(stage/'llvm',tools/'llvm')
        run([assets['7zr.exe'],'x','-y','-o'+str(stage/'7zip'),assets['7zip-installer.exe']],tools/'bootstrap.log')
        merge_tree(stage/'7zip',tools/'7zip-full')
        seven=tools/'7zip-full/7z.exe'
        if not seven.is_file():raise RuntimeError('Pinned 7-Zip extraction did not provide the console tool')
        run([seven,'x','-y','-o'+str(stage/'upstream'),assets['protoinput-portable.exe']],tools/'bootstrap.log')
        native=list((stage/'upstream').rglob('ProtoInputLoader64.dll'))
        if len(native)!=1:raise RuntimeError('Pinned upstream runtime layout changed')
        merge_tree(native[0].parent,tools/'upstream-runtime/runtime')
        # Materialize the exact files consumed by the build/release scripts.
        for name,path in assets.items():
            destination=downloads/name
            if path!=destination and not destination.exists():shutil.copy2(path,destination)
        assert stage.resolve().is_relative_to(tools)
    if not args.skip_rust:
        env=os.environ.copy();env['CARGO_HOME']=str(tools/'cargo');env['RUSTUP_HOME']=str(tools/'rustup')
        cargo=tools/'cargo/bin/cargo.exe'
        if not cargo.exists():
            run([downloads/'rustup-init.exe','-y','--no-modify-path','--profile','minimal','--default-host',manifest['rust_host'],
                '--default-toolchain',manifest['rust_toolchain']],tools/'bootstrap.log',env)
        run([tools/'cargo/bin/rustup.exe','toolchain','install',manifest['rust_toolchain']+'-'+manifest['rust_host'],'--profile','minimal','--no-self-update'],tools/'bootstrap.log',env)
    (tools/'bootstrap-receipt.json').write_text(json.dumps({'schema':1,'rust':not args.skip_rust,
        'assets':{name:sha(path) for name,path in assets.items()}},indent=2),encoding='utf-8')
    print(json.dumps({'passed':True,'native_inputs_materialized':True,'rust_prepared':not args.skip_rust}),flush=True)


if __name__=='__main__':main()
