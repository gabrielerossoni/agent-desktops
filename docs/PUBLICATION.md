# Repository publication boundary

This repository contains source code, tests, pinned provenance, applicable licenses and curated documentation. It is initially private. Do not equate private visibility with a secret store.

Excluded: runtime state and authentication keys, browser profiles, configuration backups, `.env` and private keys, local SDK runtime discovery, toolchains/caches, compiled libraries/executables, build archives, screenshots/raw UI exports and historical QA dumps. Existing local files are preserved, not deleted. Approved images are the synthetic GDI banner and the generated AgentDesktops plugin icon under codex-plugin/plugins/agent-desktops/assets. Icon provenance and its prompt are retained alongside the asset; neither image contains personal screenshots. Reviewed local technology logos and their license/provenance are also allowed under docs/assets/stack.

`SOURCE_FILES.sha256.json` describes the original source import, not the current edited checkout. `UPSTREAM.json`, `THIRD_PARTY_NOTICES.md` and the vendored license files retain provenance. ProtoInput is vendored as ordinary source, not a Git submodule. Upstream workflow definitions are retained under `packaging/upstream-workflows` for reference; they are not automatically enabled for this repository.

Before each push: inspect staged paths and diff, reject runtime/private/binary paths and oversized files, scan staged text with redacted output, run the relevant checks and verify the remote visibility and commit after pushing. Use a verified GitHub noreply commit identity. Do not commit full personal configuration, authorization material, raw tool responses or screenshots of personal apps.

GitHub CI runs deterministic Windows Python/client contracts, the public SDK contract and a native UIA/capture worker build, with read-only token permissions and pinned actions. It does not launch a live app, install the service, inject hooks, publish artifacts or certify hardware behavior. Native/live tests require an explicitly authorized local session.

## Public launch checklist

The repository stays private until the owner explicitly requests publication. Preparing settings or merging this PR does not change visibility. Local scan reports and administrative snapshots remain outside Git.

### Active repository controls

- Main ruleset: PR required, checks from the GitHub Actions app (`contracts`, `native-helper`, `repository-hygiene`), up-to-date branch, resolved conversations, linear history, no force-push/deletion and no bypass actors.
- Squash merges and automatic branch deletion; auto-merge is available only through normal protected-branch checks.
- Sole-maintainer review policy: no mandatory independent approval that would deadlock owner-authored PRs. CODEOWNERS provides routing. Add mandatory approvals when another trusted maintainer is available.
- CI runs once per pull-request update and on main pushes, avoiding duplicate feature-branch runs.
- Actions: GitHub-owned actions only, full SHA pins, read-only default tokens, no workflow review approval and no personal self-hosted desktop runner.
- Dependabot vulnerability alerts/security fixes and periodic Actions/Cargo update proposals.
- Immutable `v*` release tags: creation is allowed; later updates/deletion are blocked.

The JSON ruleset definitions under `.github/rulesets` are reviewable configuration, not evidence that a remote rule is active. Always verify the API after applying them. The third required check is enabled once its first successful PR run exists.

### Before changing visibility

1. Merge the reviewed preparation PR with all required checks passing. Do not bypass main protections.
2. Verify a fresh full-history secret scan and inspect staged/tracked paths. Three exact Gitleaks fingerprints in `.gitleaksignore` cover an RFC6455 sample nonce, an ABI test constant and a public OpenGL function identifier; no directory or rule is blanket-excluded.
3. Confirm licenses and notices, accurate runtime limitations and synthetic-only public images. Public source does not certify universal compatibility, signed binaries or a production-ready installer.
4. Check repository Actions secrets, deployment integrations and collaborators in GitHub settings before inviting contributors. Keep credentials and personal runtime files local. This preparation does not remove existing GitHub App access.

### Enable immediately when public

GitHub currently rejects hosted secret scanning and private vulnerability reporting for this private repository. After the owner-authorized visibility change, apply and read back:

```powershell
gh api --method PATCH repos/gabrielerossoni/agent-desktops --input .github/public-security-settings.json
gh api --method PUT repos/gabrielerossoni/agent-desktops/private-vulnerability-reporting
gh api --method PUT repos/gabrielerossoni/agent-desktops/actions/permissions/fork-pr-contributor-approval -f approval_policy=all_external_contributors
```

Verify secret scanning and push protection are enabled, the private advisory form is reachable, and all outside contributors require workflow approval. The CodeQL workflow activates on public push/PR/schedule/manual events for Python and JavaScript. Dispatch it once and verify successful analysis; it does not cover the native Rust/C/C++ boundary.

Never use `pull_request_target` to execute fork code, add deployment/admin secrets to contribution CI, or loosen branch checks to accept a failed release. There is no automated visibility change or administrator-token workflow in this repository.
