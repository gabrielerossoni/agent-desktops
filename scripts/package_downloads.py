"""Make the user-facing release assets from a verified portable runtime.

Never ship local state or arbitrary extra files from the build directory.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import zipfile
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agentdesktops.release import verify
from scripts.build_release import archive_file
from scripts.check_skill_evidence import check

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = 'gabrielerossoni/agent-desktops'


def package(runtime, output, tag, root=ROOT):
    runtime, output, root = Path(runtime), Path(output), Path(root)
    if not re.fullmatch(r'v\d+\.\d+\.\d+(?:-[a-z0-9.-]+)?', tag):
        raise ValueError('Use an immutable release tag such as v0.3.1')
    manifest = verify(runtime)
    evidence = check(root)
    # A separately installed skill and the runtime must describe the same protocol.
    for path in (root / 'skills/agent-desktops').rglob('*'):
        if path.is_file() and (runtime / path.relative_to(root)).read_bytes() != path.read_bytes():
            raise ValueError('Runtime and downloadable skill differ')
    output.mkdir(parents=True, exist_ok=True)
    names = ['AgentDesktops-windows-x64.zip', 'agent-desktops-skill.zip', 'install-manifest.json', 'SHA256SUMS']
    if any((output / name).exists() for name in names):
        raise ValueError('Output assets already exist; do not overwrite a release')
    runtime_zip, skill_zip = (output / name for name in names[:2])
    with zipfile.ZipFile(runtime_zip, 'w') as archive:
        for name in sorted([*manifest['files'], 'release-manifest.json']):
            archive_file(archive, runtime / name, name)
    with zipfile.ZipFile(skill_zip, 'w') as archive:
        for path in sorted((root / 'skills/agent-desktops').rglob('*')):
            if path.is_file():
                archive_file(archive, path, path.relative_to(root / 'skills'))
    base = f'https://github.com/{REPOSITORY}/releases/download/{tag}/'
    assets = {path.name: {'url': base + path.name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                          'bytes': path.stat().st_size} for path in (runtime_zip, skill_zip)}
    metadata = {'schema_version': 1, 'repository': 'https://github.com/' + REPOSITORY, 'tag': tag,
        'runtime_version': manifest['version'], 'platform': 'windows-x64', 'status': 'experimental',
        'transport': 'MCP stdio', 'skill_format': 'Agent Skills', 'assets': assets,
        'skill_scan': evidence, 'install_guide': f'https://github.com/{REPOSITORY}/blob/{tag}/INSTALL.md',
        'qualified_environment': 'Windows 11 25H2 build 26200.9711; controlled Win32 apps and Brave',
        'trust': 'SHA256 verifies bytes, not publisher identity or absence of malware. Static scan covers only the skill.'}
    (output / names[2]).write_text(json.dumps(metadata, indent=2) + '\n', encoding='utf-8', newline='\n')
    (output / names[3]).write_text(''.join(hashlib.sha256((output / name).read_bytes()).hexdigest() + '  ' + name + '\n'
        for name in names[:3]), encoding='utf-8', newline='\n')
    return metadata


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--tag', required=True)
    args = parser.parse_args()
    print(json.dumps(package(args.runtime, args.output, args.tag), indent=2))
