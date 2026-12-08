<p align="center">
  <img src="codex-plugin/plugins/agent-desktops/assets/icon.png?v=0.3.2" width="128" alt="AgentDesktops — layered blue desktop windows and a white pointer">
</p>

<h1 align="center">AgentDesktops</h1>

<p align="center"><strong>Let agents work. Keep your desktop.</strong></p>
<p align="center">Background GUI automation on native Windows virtual desktops,<br>with a dedicated virtual mouse and keyboard for each activity.</p>

<p align="center">
  <a href="#compatibility"><img src="docs/assets/stack/windows.svg" width="56" height="56" alt="Windows" title="Native Windows desktops"></a>&nbsp;
  <a href="docs/BUILD.md"><img src="docs/assets/stack/rust.svg" width="56" height="56" alt="Rust" title="Native Rust engine"></a>&nbsp;
  <a href="docs/BUILD.md"><img src="docs/assets/stack/python.svg" width="56" height="56" alt="Python" title="Python broker"></a>&nbsp;
  <a href="docs/RUNTIME_API.md"><img src="docs/assets/stack/nodejs.svg" width="56" height="56" alt="Node.js" title="JavaScript client and adapters"></a>&nbsp;
  <a href="codex-plugin/README.md"><img src="docs/assets/stack/mcp.svg" width="56" height="56" alt="Model Context Protocol" title="Codex and MCP integration"></a>
</p>

<p align="center">
  <a href="https://github.com/gabrielerossoni/agent-desktops/actions/workflows/agentdesktops.yml"><img src="https://github.com/gabrielerossoni/agent-desktops/actions/workflows/agentdesktops.yml/badge.svg?branch=main" alt="AgentDesktops checks"></a><br>
  <sub>Windows 11 &nbsp;·&nbsp; <a href="codex-plugin/README.md">Codex plugin 0.3.2</a> &nbsp;·&nbsp; <a href="LICENSE">MIT license</a></sub>
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#compatibility">Compatibility</a> ·
  <a href="docs/RUNTIME_API.md">API</a> ·
  <a href="docs/BUILD.md">Build</a>
</p>

---

AgentDesktops gives each agent activity a named **Win+Tab desktop**. Apps launch and run there while you keep using your own desktop. Visit an activity to watch it work, then switch back whenever you want. Visiting keeps the agent running.

## Your work and the agent's work, side by side

| Your desktop | The agent's desktop |
| --- | --- |
| Keep typing, browsing and using your apps | Launch supported apps in the background |
| Keep control of your physical mouse and keyboard | Use scoped virtual mouse and keyboard input |
| Visit with Win+Tab when you want to observe | Continue working while you watch |
| Pause or resume from the activity indicator | Keep a descriptive title and its own job state |

- **Background launch.** Guarded windows are assigned before becoming visible.
- **Owned targets.** Leases, process identities and fresh frame references bind actions to the activity.
- **Readable UI.** UIA3 trees and indexed controls support value replacement and accessibility actions.
- **Scoped capture.** PrintWindow and Windows Graphics Capture provide window-relative images and diagnostics.
- **Clean lifecycle.** Release preserves open apps and documents. An owned empty desktop is collected after its apps close.
- **Local integration.** A recognizable Codex plugin reuses the installed MCP runtime and authenticated JavaScript client.

## Quick start

### 1. Install the runtime

Use a locally built portable distribution. From its extracted directory:

```powershell
.\AgentDesktops.exe --manage verify
.\AgentDesktops.exe --manage install --start
```

The per-user runtime installs under `%LOCALAPPDATA%/AgentDesktops`. See [installation, updates and rollback](docs/RELEASE.md), or [build a distribution from source](docs/BUILD.md).

### 2. Add the Codex plugin

From this source checkout:

```powershell
codex plugin marketplace add ./codex-plugin
codex plugin add agent-desktops@agent-desktops-local
```

Open **AgentDesktops** in the Codex Plugins directory. If the catalog is already open and has not refreshed, reopen Codex when convenient. The plugin adds its own icon, description and three Italian starter prompts. It uses the existing runtime and registration.

### 3. Give it a task

```text
Use AgentDesktops to open Brave on a desktop called "Shopping list".
Work in the background and keep my current desktop unchanged.
Observe the app before acting, and verify the result afterward.
```

External apps need a reviewed, exact-executable grant in the [local app policy](docs/RUNTIME_API.md#local-application-grants). A changed executable hash requires a new grant. Personal browser profiles and existing app instances remain unowned.

## How it works

| Step | What happens |
| --- | --- |
| **Describe** | One stable work key and a descriptive title identify an activity. |
| **Launch** | The broker assigns a native desktop and starts a guarded app there. |
| **Observe** | Scoped images and optional accessibility trees describe owned windows. |
| **Act** | Virtual input or supported UIA patterns target a fresh observation. |
| **Release** | Routing ends; windows and documents stay open when needed. |

A soft blue activity indicator appears when you visit the assigned desktop. Its controls pause or resume the job. Windows, keyboard state and cursor state stay bound to the activity. Uncertain delivery requires inspection before another attempt.

<details>
<summary><strong>Preview the activity indicator</strong></summary>

![Synthetic preview of the desktop activity indicator](docs/assets/banner.png)

*Synthetic GDI preview with example text; not a screenshot of a personal desktop.*

</details>

## Compatibility

**Status: experimental, locally qualified runtime.** The current evidence covers controlled Win32 apps and Brave on **Windows 11 25H2, build 26200.9711**. Capture and accessibility depend on each application's providers.

| Area | Current scope |
| --- | --- |
| Desktop isolation | Native Win+Tab desktops in the current Windows session |
| Input | Per-job virtual pointer/keyboard; modifiers, multi-click, scroll and bounded drag paths |
| Observation | UIA3, fresh element/frame IDs, scoped PrintWindow/WGC and related normal dialogs |
| Integrations | Codex MCP/client, window API and public OpenAI ComputerDriver adapter |
| Recovery | Explicit resume, native attachment quarantine and transactional update/rollback |
| Further qualification | Other apps/builds, packaged apps, mixed DPI/monitors, lock/sleep and special UI surfaces |

> [!IMPORTANT]
> AgentDesktops is an independent skill/plugin workflow. It does **not** transparently replace Codex's internal `@oai/sky` runtime. Native desktops share your Windows account, filesystem, session and audio; they are not security sandboxes. Elevated apps and the secure desktop are outside the qualified workflow.

Executables are manifest-verified; publisher signing is a remaining distribution gate. See the [integration boundaries and remaining qualification](docs/RUNTIME_GAPS.md).

## Develop and verify

A source checkout is separate from the installed runtime. Use **Python 3.12+** and **Node 22+** for deterministic contracts:

```powershell
python -m unittest discover -s agentdesktops/tests -p 'test_*.py'
node --test sdk/client.test.mjs sdk/window-client.test.mjs
```

GitHub Actions runs the contracts, the public SDK contract and a native UIA/capture worker build. Live GUI tests use controlled local apps and are separate from CI. Pinned native toolchains and compiled dependencies stay outside Git.

| Guide | Purpose |
| --- | --- |
| [Runtime API](docs/RUNTIME_API.md) | MCP operations, adapters, app grants and lifecycle |
| [Build](docs/BUILD.md) | Pinned private bootstrap and native builds |
| [Install and recover](docs/RELEASE.md) | Installation, updates, rollback and removal |
| [Codex plugin](codex-plugin/README.md) | Plugin installation, appearance and version |
| [Behavior and verification](docs/AGENTDESKTOPS.md) | Detailed implementation notes |
| [Integration boundaries](docs/RUNTIME_GAPS.md) | What is implemented and what remains unqualified |

## Contribute and get help

Read [CONTRIBUTING.md](CONTRIBUTING.md) for a focused PR workflow and validation, [SUPPORT.md](SUPPORT.md) for usage help, and [SECURITY.md](SECURITY.md) for private vulnerability reporting. Community interactions follow [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

`main` requires pull requests, passing CI and resolved conversations. Secret scanning of Git history and publication-boundary checks run alongside the runtime contracts. Dependabot proposes reviewed updates. See the [public-launch checklist](docs/PUBLICATION.md#public-launch-checklist) for the remaining visibility-dependent settings.

## Provenance and license

The starting source was copied from pinned archives of [ProtoInputMultiPlex](https://github.com/KTheMan/ProtoInputMultiPlex) and [ProtoInput](https://github.com/Ilyaki/ProtoInput), then extended for background agent desktops. This repository has its own Git history.

[UPSTREAM.json](UPSTREAM.json) records the imports, pinned components and artifact hashes. [README.upstream.md](README.upstream.md), the original notices and the [import-time file inventory](SOURCE_FILES.sha256.json) are retained.

Project source is [MIT licensed](LICENSE). Third-party libraries and OCR models retain their own terms; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). The [publication boundary](docs/PUBLICATION.md) excludes credentials, runtime state, browser profiles, toolchains and raw GUI captures.
