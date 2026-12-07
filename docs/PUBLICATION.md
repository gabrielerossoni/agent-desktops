# Repository publication boundary

This repository contains source code, tests, pinned provenance, applicable licenses and curated documentation. It is initially private. Do not equate private visibility with a secret store.

Excluded: runtime state and authentication keys, browser profiles, configuration backups, `.env` and private keys, local SDK runtime discovery, toolchains/caches, compiled libraries/executables, build archives, screenshots/raw UI exports and historical QA dumps. Existing local files are preserved, not deleted. Approved images are the synthetic GDI banner and the generated AgentDesktops plugin icon under codex-plugin/plugins/agent-desktops/assets. Icon provenance and its prompt are retained alongside the asset; neither image contains personal screenshots.

`SOURCE_FILES.sha256.json` describes the original source import, not the current edited checkout. `UPSTREAM.json`, `THIRD_PARTY_NOTICES.md` and the vendored license files retain provenance. ProtoInput is vendored as ordinary source, not a Git submodule. Upstream workflow definitions are retained under `packaging/upstream-workflows` for reference; they are not automatically enabled for this repository.

Before each push: inspect staged paths and diff, reject runtime/private/binary paths and oversized files, scan staged text with redacted output, run the relevant checks and verify the remote visibility and commit after pushing. Use a verified GitHub noreply commit identity. Do not commit full personal configuration, authorization material, raw tool responses or screenshots of personal apps.

GitHub CI runs deterministic Windows Python/client contracts, the public SDK contract and a native UIA/capture worker build, with read-only token permissions and pinned actions. It does not launch a live app, install the service, inject hooks, publish artifacts or certify hardware behavior. Native/live tests require an explicitly authorized local session.
