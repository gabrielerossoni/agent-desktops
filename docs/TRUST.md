# Trust, evidence and limits

The [published SkillSpector result](security/skill-scan.json) describes the exact `skills/agent-desktops` directory distributed in the skill ZIP. The [indicator](assets/skill-scan.svg) links here so its meaning can be checked.

**What was checked:** SkillSpector static analysis with `--no-llm`, scanner version, UTC scan timestamp, directory fingerprint, completion state and findings counts. The report is sanitized to remove local paths. The original full result stays local. This is a maintainer-run scan, not third-party certification.

**What was not checked by this scan:** the native runtime, injected modules, application behavior, models, MCP client implementation or future downloads. A clean static result is not proof that software is safe. SHA256 integrity and a malware analysis are different checks. Windows virtual desktops share a user session and audio; they are not a security sandbox for hostile programs.

## Reproduce the skill scan

Install the exact scanner version recorded in the JSON report in a separate environment, then run its public CLI:

```powershell
skillspector scan .\skills\agent-desktops --no-llm --format json
python scripts/check_skill_evidence.py
```

The second command checks the recorded fingerprint against current file names and bytes; it does **not** rerun the scanner. CI fails when the skill changes without refreshed evidence. Dependency advisory lookups may use OSV.dev. Scanner provenance: [SkillSpector on PyPI](https://pypi.org/project/skillspector/). Review the scanner before installing it.

## Release integrity

Each release contains `SHA256SUMS`, a versioned `install-manifest.json`, a Windows archive with its internal file manifest, and a separate small skill archive. All runtime dependency notices and corresponding source are retained. The release builder includes only manifest-listed files and refuses existing output assets. Builds are unsigned; hashes from the same GitHub account are integrity evidence, not an independent publisher signature.

The [CI workflow](../.github/workflows/agentdesktops.yml), [security policy](../SECURITY.md), [qualification limits](../README.md#compatibility), [runtime gaps](RUNTIME_GAPS.md) and [publication checklist](PUBLICATION.md) provide additional evidence. Report vulnerabilities through the security policy, not a public issue containing credentials or personal screenshots.
