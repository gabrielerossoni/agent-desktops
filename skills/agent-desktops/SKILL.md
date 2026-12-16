---
name: agent-desktops
description: Use for Windows background computer use when a user wants to keep using their PC while an AI agent operates apps on dedicated native Win+Tab desktops, with independent virtual mouse and keyboard. Use when asked to automate Windows apps without taking over the personal desktop, or to watch an agent on another desktop while it continues.
license: MIT
compatibility: Windows x64, locally qualified on Windows 11 25H2. Requires the AgentDesktops native runtime and a local MCP client. Cloud-only chats cannot access the Windows session. Agent Skills support is optional when the client can load these instructions manually.
metadata:
  author: gabrielerossoni
  version: "0.4.0"
  repository: "https://github.com/gabrielerossoni/agent-desktops"
---

# AgentDesktops: background Windows computer use

Use the registered `agent_desktop` MCP tool. This workflow is agent-neutral: it does not require Codex, Claude or a particular model. Keep file operations, shells and connectors on their normal routes.

## Setup and connection

If `agent_desktop` is unavailable, follow [the installation guide](https://github.com/gabrielerossoni/agent-desktops/blob/main/INSTALL.md). Download the **Windows runtime** in addition to this skill; the skill ZIP contains instructions, not the native engine. Verify release checksums and runtime manifest before executing it. Register its absolute launcher path in the user's chosen local MCP client, preserving all other servers and native approval settings. Do not silently install to every detected client.

First call `agent_desktop` with `{"operation":"capabilities"}`. This is read-only and needs no desktop. Confirm the returned capabilities before choosing an app. `list_apps` discovers executables but does not grant them. No GUI job should be launched just to check the connection.

For all clients, choose a unique opaque `activity` for each independent work item, supply a descriptive `label` at first `launch`, and retain the returned `lease`. Use these explicit fields on subsequent calls; no Codex thread metadata or JavaScript runtime is required. Read the actual tool schema for executable and input arguments. Do not send `work_key` unless using the optional Codex session bridge.

Example lifecycle (arguments shown schematically; inspect the actual schema): `capabilities` → `launch(activity, label, executable, arguments)` → retain lease → `observe(activity, lease, include_text:true)` → act using the returned window/frame references → observe again → `release(activity, lease)`.

Chromium apps receive background-rendering flags and dedicated profiles automatically. Preserve browser security mitigations. Treat blank or unsupported captures as a failure to inspect, not as evidence of a rendered page.

Display returned MCP image blocks using the client's image facility. Save binary images through the client's filesystem/image facilities; do not embed screenshot Base64 in shell commands or process arguments (Windows command-length limits). Optional JavaScript SDKs and the Codex chat bridge are documented in the repository's [runtime API](https://github.com/gabrielerossoni/agent-desktops/blob/main/docs/RUNTIME_API.md).

Keep the user's current desktop and foreground window unchanged. Create and operate the job entirely in the background. Never navigate the user to the job desktop, even for previews or tests, unless they explicitly request that navigation. The user chooses when to visit with Win+Tab. If this route is unavailable or cannot safely operate the requested app, follow the consent procedure below before using native Computer Use.

## When AgentDesktops cannot continue

First inspect the reported failure and make only a bounded, relevant recovery attempt (for example refreshing an expired observation). If the app cannot be isolated/captured/controlled, or the MCP/client is unavailable, explain the concrete reason and ask the user whether native Computer Use may operate on their personal desktop for this activity. Make clear that it may move the physical mouse and keyboard and interrupt their work.

For an Italian-speaking user, ask: "AgentDesktops non riesce a usare questa app: <motivo>. Posso usare Computer Use sul desktop principale per questa attività? Potrebbe muovere il mouse e la tastiera mentre lavori."

Wait for an affirmative answer. Silence, a previous activity's approval, failure of AgentDesktops, or this fallback policy itself are not permission. If the user declines, keep their desktop untouched and report the blocker. After approval, pause/release this activity's virtual input, preserve documents and use the installed Computer Use skill with its normal approvals. Do not mix the two input routes simultaneously. Once the approved activity ends, return to AgentDesktops as the default. Do not invent a successful background action or change native approvals.

## Background activity lifecycle

1. Choose one unique opaque `activity` identifier for each independent work item in this chat. Supply a descriptive work title in `label`, such as “Controllo fatture” or “Test del sito”. This becomes the exact Win+Tab desktop name. Generic agent numbers are insufficient. Call `launch` with the app executable and argument list. The broker creates the desktop and indicator automatically. Retain the returned activity and lease across tool calls and context summaries.
2. Use `observe({include_text:true})` to see owned windows, fresh screenshots and the bounded UIA3 tree. All input coordinates are physical client pixels relative to the chosen screenshot. Supply the returned `window` and `observation_id` on input; indexed elements require that exact frame. Related frames have separate windows/IDs. Observe again after mutations or expired references. A new browser instance gets a dedicated profile automatically.
3. Use `click`, `move`, `type`, `key`, `scroll` and `drag`, then observe to verify the result. `keys` is a chord such as `ctrl`, `s`; modifiers can be held through a pointer gesture. `set_value` and `secondary_action` require an observed `element_index` and supported pattern. Prefer these for a background control when appropriate. Password elements cannot be controlled through UIA. A delivery acknowledgement alone does not establish that the app changed. If `target_closed` is returned, observe the parent next.
4. The user can visit the desktop with Win+Tab and keep watching while input continues. Navigation and physical pointer movement are observation. A soft blue glow surrounds the monitor of the assigned desktop, with a centered blue banner. The banner pauses/resumes the job; physical Escape requests pause only while the user is on that job's desktop. Escape used to close Task View remains navigation. These overlays are excluded from normal screen capture. Pause otherwise only for an explicit takeover request or a failure requiring inspection.
5. On a failure, inspect job state and the actual application before retrying. An uncertain action must not be blindly repeated. Keep recovery scoped to this job. Native Computer Use leaves this workflow's desktop boundary and requires the explicit consent described above.
6. `pause` releases the job's virtual input. `resume` is explicit. `release` ends routing and preserves its application windows and documents. After a broker restart, observe the recovered, paused job and explicitly resume it with its retained lease. Do not close personal windows or adopt an already-running personal application to bypass a launch error. Launch the actual GUI executable directly; unguarded launcher/child windows outside the assigned desktop are rejected.

If the native input worker is terminated abruptly after attaching, the job is quarantined: observe in read-only mode, preserve/save documents, release and restart the affected app. Never clear native safety markers or pretend that resume can safely reuse an uncommitted attachment.

Each agent's built-in Computer Use remains a separate runtime. This skill routes the work through AgentDesktops; it does not rewrite @oai/sky or change its permissions. If both MCP and the authenticated installed client are unavailable, report the service/registration failure and inspect setup. Native Win+Tab desktops share the Windows audio system; this is not universal audio isolation. Stop and investigate unexpected repeated warnings instead of repeating input or muting the user's system volume.

The local executable policy is enforced at launch and input. `list_apps` is read-only and reports whether a discovered executable is allowed. No MCP operation can grant a new application. In all_gui mode, ordinary GUI executables and their updates need no per-executable hash grant. Reviewed mode retains exact-hash grants. Respect explicit denies and technical restrictions; MCP cannot change the local policy. For a real limitation, offer the consent-based fallback; never silently bypass it or alter native Codex approvals. Existing personal instances/profiles remain unowned. Protected/locked input desktops pause work; unlocking requires explicit resume.

Advanced integrations can import `sdk/window-client.mjs` or `sdk/computer-driver.mjs` beside the installed client. The latter follows the public OpenAI SDK ComputerDriver contract; pending safety approvals remain the SDK/application's responsibility. It does not replace the proprietary native runtime. Auto capture tries only scoped PrintWindow/WGC; unsupported/blank content requires inspection; native Computer Use is available only after the user consents to the personal-desktop fallback.
