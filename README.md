# AgentDesktops

Native Windows virtual desktops for AI agents, with scoped virtual mouse and keyboard input and background GUI automation.

Each activity gets a named Win+Tab desktop. You can keep using your own desktop, or visit an agent's desktop to watch it work without pausing it. No VM or extra RDP session is required.

![Synthetic preview of the activity indicator](docs/assets/banner.png)

## What it does

- Launches supported apps into their assigned desktop without navigating away from your current desktop.
- Routes input to owned processes, using leases and process creation identities to reject unrelated or stale targets.
- Shows a blue activity indicator with pause/resume controls when you visit the assigned desktop.
- Keeps apps open when a job is released; collects an owned empty desktop after its apps exit, subject to ownership and visibility checks.
- Provides an MCP tool and an authenticated JavaScript client for Codex chats.
- Observes owned windows through UIA3 and scoped PrintWindow/WGC capture, with fresh element/frame references.
- Exposes a window API and a public OpenAI ComputerDriver, plus hash-pinned local application grants.
- Packages an independent per-user runtime with manifest verification, update, rollback and uninstall support.

## Status and boundaries

This is an experimental alternative computer-use workflow for qualified applications. It does **not** transparently replace Codex's internal `@oai/sky` runtime. The skill routes work through this project's MCP/client interface.

Background launch, capture, input, accessibility and recovery have been exercised with controlled Win32 apps and Brave on Windows 11 25H2 build 26200.9711. These bounded results do not establish compatibility with every app or Windows build. Capture and accessibility remain provider-dependent; unsupported cases fail without global input fallback.

Win+Tab desktops share the Windows user, filesystem, session and audio. They are not security sandboxes. Elevated apps and the secure desktop are outside the qualified workflow.

See [runtime parity gaps](docs/RUNTIME_GAPS.md), [behavior and verification notes](docs/AGENTDESKTOPS.md) and [the original project specification](PROGETTO.md).

## Codex plugin

The optional local [Codex plugin](codex-plugin/README.md) adds an AgentDesktops card, blue icon and Italian starter prompts. It reuses the installed runtime and existing MCP registration; it does not add another broker or hooks.

## Source checkout

Cloning this repository does not install or activate the service. Python 3.12+ and Node 22+ run the deterministic contracts:

```powershell
python -m unittest discover -s agentdesktops/tests -p 'test_*.py'
node --test sdk/client.test.mjs sdk/window-client.test.mjs
```

Native toolchains and compiled dependencies are intentionally excluded. A pinned private bootstrap prepares the documented inputs; see [BUILD.md](docs/BUILD.md). Hosted CI runs contracts and compiles the new UIA/capture worker; it does not inject processes or operate a desktop.

For a locally built portable distribution, follow [installation and recovery](docs/RELEASE.md). The installer generates machine-specific SDK configuration and expands the skill's installation-path placeholder. Do not copy private runtime state or browser profiles into a checkout.

See [RUNTIME_API.md](docs/RUNTIME_API.md) for adapters, local application grants, fresh observations and lifecycle rules.

## Provenance and licenses

The initial source was copied from pinned source archives of [ProtoInputMultiPlex](https://github.com/KTheMan/ProtoInputMultiPlex) and [ProtoInput](https://github.com/Ilyaki/ProtoInput), then extended for background agent desktops. This repository starts its own Git history; it is not an upstream clone or fork.

[UPSTREAM.json](UPSTREAM.json) records original imports, pinned versions and local artifact hashes; its import-time Git flag describes the original copy. [README.upstream.md](README.upstream.md) and original notices are retained. The source uses the [MIT license](LICENSE), with separately licensed third-party components and OCR models; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Preserve their individual terms.

[Publication boundaries](docs/PUBLICATION.md) explain excluded local state, credentials, toolchains, binaries and raw GUI test captures. Historical upstream workflow definitions are retained under `packaging/upstream-workflows` as references.
