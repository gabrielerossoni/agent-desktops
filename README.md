<p align="center">
  <img src="codex-plugin/plugins/agent-desktops/assets/icon.png" width="128" alt="AgentDesktops — layered blue desktop windows and a white pointer">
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
  <a href="https://github.com/gabrielerossoni/agent-desktops/actions/workflows/agentdesktops.yml"><img src="docs/assets/ci-checks.svg" alt="CI checks - open current GitHub Actions results"></a><br>
  <sub>Windows 11 &nbsp;&middot;&nbsp; <a href="codex-plugin/README.md">Codex plugin 0.4.0</a> &nbsp;&middot;&nbsp; <a href="LICENSE">MIT license</a></sub>
</p>

<p align="center">
  <a href="INSTALL.md">Download &amp; install</a> &middot;
  <a href="#quick-start">Quick start</a> &middot;
  <a href="#how-it-works">How it works</a> &middot;
  <a href="#compatibility">Compatibility</a> &middot;
  <a href="docs/RUNTIME_API.md">API</a> &middot;
  <a href="docs/BUILD.md">Build</a>
</p>

---

**Keep typing while your AI agent works in another Windows app.** AgentDesktops gives each task a native Win+Tab desktop, a virtual pointer and a keyboard. Watch a task without pausing it. No VM or RDP session is needed.

[**Download 0.4.1 RC3 for Windows x64**](https://github.com/gabrielerossoni/agent-desktops/releases/download/v0.4.1-rc.3/AgentDesktops-windows-x64.zip) · [Verify and install](INSTALL.md) · [10 live test results](https://github.com/gabrielerossoni/agent-desktops/releases/tag/v0.4.1-rc.3)

Experimental and unsigned. Tested on Windows 11 25H2 with Win32 test apps and Brave. Requires a local MCP client. All desktops share your Windows account.

### Try it with a disposable task

After [setup](INSTALL.md), authorize Brave in your local app policy and give your agent this prompt. Keep typing in a separate window while it runs.

> Use AgentDesktops to open Brave with a fresh profile on a desktop called “Background test”. Open the local file `agentdesktops/tests/browser-fixture.html` from the extracted runtime. Wait for the page to render. Type “hello from the background” into the text field, click “Conferma” once and verify that the counter reads 1. Leave the tab open and release the job. Stop if the target is unclear.

[Report your app and Windows build](https://github.com/gabrielerossoni/agent-desktops/issues/new?template=compatibility.yml) · [Ask a setup question](https://github.com/gabrielerossoni/agent-desktops/discussions)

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
- **Agent-neutral integration.** A standard local MCP server and portable Agent Skill work independently of the optional Codex plugin.

## Download and install with your agent

[**Windows runtime**](https://github.com/gabrielerossoni/agent-desktops/releases/download/v0.4.1-rc.3/AgentDesktops-windows-x64.zip) &middot; [**Agent Skill ZIP**](https://github.com/gabrielerossoni/agent-desktops/releases/download/v0.4.1-rc.3/agent-desktops-skill.zip) &middot; [Checksums](https://github.com/gabrielerossoni/agent-desktops/releases/download/v0.4.1-rc.3/SHA256SUMS) &middot; [Installation guide](INSTALL.md)

[![SkillSpector static scan — exact skill directory only](docs/assets/skill-scan.svg)](docs/TRUST.md)

For **any compatible local Windows agent**: connect the MCP stdio runtime and install the standard Agent Skill. No Codex-specific API or JavaScript runtime is required. The skill alone does not include the native engine. Codex is locally exercised; other clients require their own integration tests. See [client requirements](INSTALL.md#2-activate-the-runtime-and-connect-your-mcp-client).

```powershell
npx skills add gabrielerossoni/agent-desktops --skill agent-desktops
```

This selects instructions for your chosen client; [download and verify the runtime](INSTALL.md) separately. For the exact release version, use the Agent Skill ZIP above. Cloud-only chats cannot use a local Windows session through a skill alone.

Copy this request to your local agent:

> Install AgentDesktops from https://github.com/gabrielerossoni/agent-desktops. Follow INSTALL.md, verify the release checksums and runtime manifest, connect the MCP server and add the skill for this client. Preserve my other settings and native approvals. Check capabilities without opening apps or switching my desktop. Report the actual result.

The scan indicator covers the exact skill directory, with version, date and fingerprint in the [report](docs/security/skill-scan.json). It is a maintainer-run static scan, not runtime certification. [Trust and limitations](docs/TRUST.md) &middot; [FAQ](docs/DISCOVERY.md) &middot; [Machine-readable index](llms.txt).

## Quick start

RC3 includes [configuration exports for VS Code, Codex and other local MCP clients](INSTALL.md#2-activate-the-runtime-and-connect-your-mcp-client). Check the [compatibility limits](#compatibility) before deploying.

The following managed installer and presentation plugin are optional **Codex-specific** conveniences. Other agents use the [portable MCP path](INSTALL.md#2-activate-the-runtime-and-connect-your-mcp-client).

### 1. Install the runtime

Use the verified Windows download or a locally built portable distribution. From its extracted directory:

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

The [local app policy](docs/RUNTIME_API.md#local-application-grants) supports `all_gui` access without per-executable hash grants, including app updates. Explicit denies and owned-window/session boundaries still apply. If an app cannot be isolated or observed, the agent asks for permission before using native Computer Use on the personal desktop.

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

`main` requires pull requests, passing CI and resolved conversations. Secret scanning of Git history and publication-boundary checks run alongside the runtime contracts. Dependabot proposes reviewed updates. See the [public-launch checklist](docs/PUBLICATION.md#public-launch-checklist) for the repository controls.

## Provenance and license

The starting source was copied from pinned archives of [ProtoInputMultiPlex](https://github.com/KTheMan/ProtoInputMultiPlex) and [ProtoInput](https://github.com/Ilyaki/ProtoInput), then extended for background agent desktops. This repository has its own Git history.

[UPSTREAM.json](UPSTREAM.json) records the imports, pinned components and artifact hashes. [README.upstream.md](README.upstream.md), the original notices and the [import-time file inventory](SOURCE_FILES.sha256.json) are retained.

Project source is [MIT licensed](LICENSE). Third-party libraries and OCR models retain their own terms; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). The [publication boundary](docs/PUBLICATION.md) excludes credentials, runtime state, browser profiles, toolchains and raw GUI captures.
