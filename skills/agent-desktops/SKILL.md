---
name: agent-desktops
description: Use for Windows computer-use work when the user wants to keep using their PC while Codex operates apps on dedicated native Win+Tab desktops. Route desktop GUI actions through the registered agent_desktop MCP tool, with job-owned windows, virtual mouse and virtual keyboard. Also use when the user names AgentDesktops or asks to observe an agent on another desktop without stopping it.
---

# AgentDesktops computer use

Use the `agent_desktop` MCP tool for the isolated Windows GUI workflow. Connectors, file operations and shell work keep their existing routes.

When a persistent JavaScript runtime is available, the installed client binds the job to the actual Codex chat automatically and reconnects its lease server-side. It is also the supported route when this already-open chat has not refreshed its MCP tool catalog. Load it through the JavaScript tool:

```js
var { connect } = await import('file:///__AGENTDESKTOPS_HOME__/sdk/client.mjs');
var desktops = await connect(nodeRepl.requestMeta);
var work = await desktops.job({key:'stable-work-key', label:'Controllo fatture'});
// First call: work.launch({executable:'C:/path/app.exe', arguments:[]})
// Reconnection: work.observe(). Never blindly repeat uncertain input.
```

All job methods return MCP content blocks and structuredContent. Display image blocks through the JavaScript runtime's image helper, then verify the actual app. The client uses authenticated local exchange files where the JavaScript sandbox blocks Windows pipes and loopback; it does not change sandbox permissions. The installed background service starts automatically at user sign-in. Closing the client preserves the job. Retain the stable work key in context summaries.

Chromium-based browsers receive the background-rendering flags automatically, including when a dedicated profile is supplied. Do not remove browser sandbox or security mitigations to make captures work.

To save screenshots, keep the observation inside the JavaScript runtime and write its binary images with the installed client:

```js
var observation = await work.observe();
var savedPaths = await desktops.saveImages(observation, 'C:/path/to/test/screenshot');
```

This respects the JavaScript runtime's filesystem permissions. Never embed screenshot Base64 in a PowerShell command or process argument: Windows command-line limits can reject it before execution. If write access is missing, obtain the normal scoped filesystem permission or choose an authorized workspace path. Saving a screenshot does not establish that the page rendered correctly; inspect it.

Keep the user's current desktop and foreground window unchanged. Create and operate the job entirely in the background. Never navigate the user to the job desktop, even for previews or tests, unless they explicitly request that navigation. The user chooses when to visit with Win+Tab. Do not fall back to the original Computer Use runtime or a personal application when this MCP route is unavailable.

1. Choose one unique opaque `activity` identifier for each independent work item in this chat. Supply a descriptive work title in `label`, such as “Controllo fatture” or “Test del sito”. This becomes the exact Win+Tab desktop name. Generic agent numbers are insufficient. Call `launch` with the app executable and argument list. The broker creates the desktop and indicator automatically. Retain the returned activity and lease across tool calls and context summaries.
2. Use `observe({include_text:true})` to see owned windows, fresh screenshots and the bounded UIA3 tree. All input coordinates are physical client pixels relative to the chosen screenshot. Supply the returned `window` and `observation_id` on input; indexed elements require that exact frame. Related frames have separate windows/IDs. Observe again after mutations or expired references. A new browser instance gets a dedicated profile automatically.
3. Use `click`, `move`, `type`, `key`, `scroll` and `drag`, then observe to verify the result. `keys` is a chord such as `ctrl`, `s`; modifiers can be held through a pointer gesture. `set_value` and `secondary_action` require an observed `element_index` and supported pattern. Prefer these for a background control when appropriate. Password elements cannot be controlled through UIA. A delivery acknowledgement alone does not establish that the app changed. If `target_closed` is returned, observe the parent next.
4. The user can visit the desktop with Win+Tab and keep watching while input continues. Navigation and physical pointer movement are observation. A soft blue glow surrounds the monitor of the assigned desktop, with a centered blue banner. The banner pauses/resumes the job; physical Escape requests pause only while the user is on that job's desktop. Escape used to close Task View remains navigation. These overlays are excluded from normal screen capture. Pause otherwise only for an explicit takeover request or a failure requiring inspection.
5. On a failure, inspect job state and the actual application before retrying. An uncertain action must not be blindly repeated. Keep recovery scoped to this job. Global input through @oai/sky or SendInput would leave this workflow's desktop boundary.
6. `pause` releases the job's virtual input. `resume` is explicit. `release` ends routing and preserves its application windows and documents. After a broker restart, observe the recovered, paused job and explicitly resume it with its retained lease. Do not close personal windows or adopt an already-running personal application to bypass a launch error. Launch the actual GUI executable directly; unguarded launcher/child windows outside the assigned desktop are rejected.

If the native input worker is terminated abruptly after attaching, the job is quarantined: observe in read-only mode, preserve/save documents, release and restart the affected app. Never clear native safety markers or pretend that resume can safely reuse an uncommitted attachment.

Native Codex Computer Use remains a separate runtime. This skill routes the work through AgentDesktops; it does not rewrite @oai/sky or change its permissions. If both MCP and the authenticated installed client are unavailable, report the service/registration failure and inspect setup. Native Win+Tab desktops share the Windows audio system; this is not universal audio isolation. Stop and investigate unexpected repeated warnings instead of repeating input or muting the user's system volume.

The local executable policy is enforced at launch and input. `list_apps` is read-only and reports whether a discovered executable is allowed. No MCP operation can grant a new application. If a reviewed grant is missing or its hash changed, report the exact policy error for local review; never bypass it by launching a shell or altering native Codex approvals. Existing personal instances/profiles remain unowned. Protected/locked input desktops pause work; unlocking requires explicit resume.

Advanced integrations can import `sdk/window-client.mjs` or `sdk/computer-driver.mjs` beside the installed client. The latter follows the public OpenAI SDK ComputerDriver contract; pending safety approvals remain the SDK/application's responsibility. It does not replace the proprietary native runtime. Auto capture tries only scoped PrintWindow/WGC; unsupported/blank content requires inspection, never a global screenshot/input fallback.
