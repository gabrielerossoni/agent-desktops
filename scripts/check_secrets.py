"""Run pinned Gitleaks against all available Git history; output is redacted."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import urllib.request
import zipfile

ROOT=Path(__file__).resolve().parents[1]


def main():
    pin=json.loads((ROOT/'packaging/security-tools.json').read_text(encoding='utf-8'))['gitleaks']
    version=pin['version'];expected=pin['sha256']
    if not re.fullmatch(r'\d+\.\d+\.\d+',version) or not re.fullmatch('[a-f0-9]{64}',expected):raise ValueError('Invalid security tool pin')
    name=f'gitleaks_{version}_windows_x64.zip'
    url=f'https://github.com/gitleaks/gitleaks/releases/download/v{version}/{name}'
    if pin['windows_x64_url']!=url:raise ValueError('Security tool URL must match the pinned official release')
    tools=ROOT/'.tools/security';tools.mkdir(parents=True,exist_ok=True);archive=tools/name
    if not archive.exists():
        with urllib.request.urlopen(url,timeout=60) as response:
            data=response.read(50_000_001)
        if len(data)>50_000_000 or hashlib.sha256(data).hexdigest()!=expected:raise ValueError('Security tool download failed integrity/size verification')
        archive.write_bytes(data)
    if hashlib.sha256(archive.read_bytes()).hexdigest()!=expected:raise ValueError('Security tool archive integrity mismatch')
    # Extract exact members only, never archive-selected paths or an unverified executable.
    with zipfile.ZipFile(archive) as source:
        for name in ('gitleaks.exe','LICENSE'):
            (tools/name).write_bytes(source.read(name))
    result=subprocess.run([str(tools/'gitleaks.exe'),'git','--redact','--no-banner','--log-opts=--all'],cwd=ROOT)
    if result.returncode:raise SystemExit(result.returncode)


if __name__=='__main__':main()
