"""Check tracked publication boundaries and the small Codex plugin bundle."""
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
from urllib.parse import unquote, urlsplit

ROOT=Path(__file__).resolve().parents[1]
PRIVATE_ROOTS={'.tools','data','dist','bin','runtime','.native-tools','build-native','.agentdesktops-exchange','profiles','.venv'}
PRIVATE_SUFFIXES={'.exe','.dll','.pfx','.p12','.pem','.key','.db','.sqlite','.sqlite3','.pyc','.pdb','.obj','.o','.lib','.a'}


def private_path(name):
    p=PurePosixPath(name.replace('\\','/'));parts=tuple(x.lower() for x in p.parts);base=p.name.lower();normalized='/'.join(parts)
    return (not parts or p.is_absolute() or '..' in parts or parts[0] in PRIVATE_ROOTS
        or any(x in {'node_modules','__pycache__','browser-profiles','config-backups'} for x in parts)
        or normalized in {'sdk/runtime.json','.codex/config.toml'} or base=='.agentdesktops-profile.json'
        or (base.startswith('.env') and base!='.env.example')
        or p.suffix.lower() in PRIVATE_SUFFIXES or '.sqlite-' in base)


def check(root=ROOT):
    result=subprocess.check_output(['git','ls-files','-z'],cwd=root)
    paths=[s.decode('utf-8') for s in result.split(b'\0') if s]
    errors=[name for name in paths if private_path(name)]
    if errors:raise ValueError('Private/binary paths tracked: '+', '.join(errors[:20]))
    # Published text must not depend on a browser's legacy-encoding fallback.
    documents={'README.md','INSTALL.md','llms.txt'}
    documents.update(name for name in paths if name.startswith('docs/') and name.endswith('.md'))
    for name in sorted(documents):
        (root/name).read_text(encoding='utf-8')
    readme=(root/'README.md').read_text(encoding='utf-8')
    sources=re.findall(r'<img\b[^>]*\bsrc="([^"]+)"',readme)
    sources+=re.findall(r'!\[[^\]]*\]\(([^)]+)\)',readme)
    for source in sources:
        url=urlsplit(source)
        if url.scheme or url.netloc:continue
        image=(root/unquote(url.path)).resolve()
        if url.query or not image.is_relative_to(root.resolve()) or image.relative_to(root.resolve()).as_posix() not in paths:
            raise ValueError('README image must use a tracked relative path without query parameters: '+source)
    plugin=root/'codex-plugin/plugins/agent-desktops'
    manifest=json.loads((plugin/'.codex-plugin/plugin.json').read_text(encoding='utf-8'))
    if not re.fullmatch(r'\d+\.\d+\.\d+',manifest['version']):raise ValueError('Invalid plugin version')
    if any(key in manifest for key in ('mcpServers','hooks','apps')):raise ValueError('Presentation plugin unexpectedly adds a server, hook or app registration')
    for key in ('logo','composerIcon'):
        image=(plugin/manifest['interface'][key]).resolve()
        if not image.is_relative_to(plugin.resolve()) or image.read_bytes()[:8]!=b'\x89PNG\r\n\x1a\n':raise ValueError('Invalid plugin image: '+key)
    catalog=json.loads((root/'codex-plugin/.agents/plugins/marketplace.json').read_text(encoding='utf-8'))
    entry=next(e for e in catalog['plugins'] if e['name']==manifest['name'])
    if (root/'codex-plugin'/entry['source']['path']).resolve()!=plugin.resolve():raise ValueError('Marketplace path mismatch')
    return {'tracked_files':len(paths),'private_paths':0,'plugin_version':manifest['version'],'plugin_assets':'verified'}


if __name__=='__main__':
    # Exercise representative rejects without depending on ignored runtime files.
    assert all(private_path(p) for p in ['data/token.json','.env','sdk/runtime.json','notes/key.pem','browser-profiles/state.txt','bin/probe.exe','profiles/session.json','.codex/config.toml','.TOOLS/token.json','SDK/runtime.json'])
    assert not any(private_path(p) for p in ['.env.example','agentdesktops/native/launcher.c','codex-plugin/plugins/agent-desktops/assets/icon.png','SECURITY.md'])
    print(json.dumps(check()))
