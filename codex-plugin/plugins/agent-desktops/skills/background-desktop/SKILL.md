---
name: background-desktop
description: Use AgentDesktops for Windows GUI work in background native Win+Tab desktops, with independent virtual mouse and keyboard, while the user keeps using their personal desktop. Use when the AgentDesktops plugin is selected or background desktop control is requested.
---

# AgentDesktops

Use the already registered `agent_desktop` MCP tool and the installed AgentDesktops skill for the complete lifecycle and safety rules. This plugin adds a recognizable entry in Codex and reuses the installed runtime. It does not install a second broker, register another MCP server or change app approvals.

For persistent JavaScript, the existing authenticated client is available from the standard per-user installation:

```js
let {connect} = await import('file:///' + nodeRepl.homeDir.replaceAll('\\', '/') + '/AppData/Local/AgentDesktops/sdk/client.mjs');
let desktops = await connect(nodeRepl.requestMeta);
let work = await desktops.job({key:'stable-work-key',label:'Descrizione del lavoro'});
// First execution only: await work.launch({executable:'C:/approved/app.exe',arguments:[]});
// On reconnection, observe; do not blindly relaunch or repeat uncertain input.
let observation = await work.observe({include_text:true});
```

If the runtime is installed in a custom location, use its existing stable SDK path. If unavailable or unable to operate the requested app, explain the failure and ask whether native Computer Use may control the personal desktop for this activity. State that it can move the physical mouse/keyboard and interrupt the user. Wait for explicit approval; never switch automatically or reuse approval from a different activity. After approval, pause/release virtual input and follow the installed Computer Use skill and its native approvals. If declined, stop with the blocker.

- Keep each independent activity on its own descriptively named desktop. Never navigate or activate the user's desktop. Visiting with Win+Tab keeps the activity running.
- Use only owned windows and fresh observation IDs/element indexes. Inspect the returned image/tree before acting; verify actual application results afterward.
- Use scoped virtual input or observed UIA patterns. Respect the installed executable policy (all_gui permits ordinary GUI apps without per-file grants; reviewed mode pins hashes). No plugin operation changes this policy, adopts personal profiles or approves sensitive transactions.
- Save screenshots as binary files through `desktops.saveImages`; never embed Base64 in shell arguments.
- Pause/resume explicitly when appropriate. After uncertain delivery, inspect before retrying. Quarantined attachments require saving/releasing/restarting the affected app.
- Release routing when work ends. Preserve open documents/windows unless the task calls for closing them. Owned empty desktops are collected after their applications close.

Native Codex Computer Use remains a separate runtime. Win+Tab desktops share the Windows account, files, session and audio. Preserve existing models, permissions and hook trust.
