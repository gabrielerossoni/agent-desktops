"""Verify published scan evidence still describes the exact shipped skill bytes.

This verifies freshness and recorded scope, not the scanner's security judgment.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def fingerprint(directory):
    digest = hashlib.sha256()
    for path in sorted(Path(directory).rglob('*')):
        if path.is_file():
            if path.is_symlink():
                raise ValueError('Skill links cannot be published')
            digest.update(path.relative_to(directory).as_posix().encode())
            digest.update(b'\0' + path.read_bytes() + b'\0')
    return digest.hexdigest()


def check(root=ROOT):
    report = json.loads((root / 'docs/security/skill-scan.json').read_text(encoding='utf-8'))
    if report['scope'] != 'skills/agent-desktops' or report['fingerprint_sha256'] != fingerprint(root / report['scope']):
        raise ValueError('Skill scan evidence is stale; rescan the exact directory')
    if report['status'] != 'clean' or report['complete'] is not True or report['issues_by_severity']:
        raise ValueError('Published skill scan is incomplete or has findings')
    if report['scanner'] != 'SkillSpector' or report['mode'] != 'static --no-llm':
        raise ValueError('Unexpected skill scanner or scope')
    return {'skill_scan_evidence': 'current', 'fingerprint_sha256': report['fingerprint_sha256']}


if __name__ == '__main__':
    print(json.dumps(check()))
