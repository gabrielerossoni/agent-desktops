# Scoped runtime API (0.3)

Use the installed `agent_desktop` MCP tool or the authenticated JavaScript client. Keep one stable work key per independent activity. If this route fails, explain the reason and ask for explicit permission before native Computer Use controls the personal desktop. Wait for an affirmative answer for this activity, then pause/release virtual input first.

```js
const {connect} = await import('file:///C:/Users/YOU/AppData/Local/AgentDesktops/sdk/client.mjs');
const desktops = await connect(nodeRepl.requestMeta);
const job = await desktops.job({key:'invoice-check', label:'Controllo fatture'});
// First execution only: await job.launch({executable:'C:/approved/app.exe',arguments:[]});
const observed = await job.observe({include_text:true,include_related:true});
const state = observed.structuredContent;
// Inspect the returned image/tree before choosing an element.
await job.set_value({window:state.window,observation_id:state.observation_id,
  element_index:chosenEdit.index,value:'Example'});
await job.observe({include_text:true});
```

The MCP response carries images as content blocks, never shell arguments. `desktops.saveImages(observed, absolutePrefix)` writes binary PNG files inside caller filesystem permissions. Inspect actual rendered content; delivery acknowledgement alone is not success.

## Operations

Global `capabilities`, `list_apps` and `list` do not adopt personal windows. Job operations are `launch`, `observe`, `click`, `move`, `type`, `key`, `scroll`, `drag`, `set_value`, `secondary_action`, `pause`, `resume` and `release`. The client binds activity/lease to the actual chat and work key.

Observation accepts `window`, `capture`, `capture_backend` (`auto`, `printwindow`, `wgc`), `include_text` and `include_related`. It returns bounded accessible elements, an `observation_id`, owned windows and screenshot metadata/IDs. Related frames have their own HWND, origin and observation ID. Do not mix frames or invent coordinates/indexes. Accessibility-only observation does not start the input engine.

Input coordinates are physical client pixels relative to the selected screenshot. Supply the observed window and observation ID. Element actions require a fresh index from that frame. Frames expire after 60 seconds and are invalidated by input, geometry/identity changes, pause/resume and release. A stale/unsupported target fails closed.

`click` supports `click_count` 1–3, `button` and held `modifiers`. `drag` supports a 2–100 point `path`. `scroll` takes an origin and `delta_x`/`delta_y` in Windows wheel units (positive y scrolls up). `keys` is a chord; unsupported names fail before any key is pressed. `type` and `set_value` are capped at 16,384 characters. Password controls cannot be set with UIA.

`secondary_action` uses only patterns listed on the observed element: Invoke, Toggle, Select, Expand, Collapse, Scroll into view and directional Scroll. It never uses SetFocus. Closing a dialog can return `target_closed:true`; observe the parent next. On timeout, treat delivery as uncertain and inspect before deciding whether to repeat it.

## Adapters

`sdk/window-client.mjs` exports `createWindowClient({client,job})`. It provides app/window listing, guarded executable launch, `get_window_state`, click/key/text/scroll/drag, value replacement and secondary actions. Cached screenshot/element references are mandatory. `activate_window` is unavailable: the user visits with Win+Tab.

`sdk/computer-driver.mjs` exports `createComputerDriver({job})`. Pass it to the public OpenAI SDK's `ComputerToolset`. It implements screenshot, click/double-click/move, drag path, keypress, scroll, type and wait. Let the official SDK handle pending safety checks and application-specific `beforeAction` decisions. The driver supports cancellation before effects, stops after uncertain delivery and requires explicit screenshot inspection before continuing. Cancellation cannot undo an action already delivered.

This structural API is qualified against OpenAI 7.33.0. It is not a loader for the native `@oai/sky` runtime, and no OpenAI API key is needed for local MCP use or the offline SDK contract test.

## Local application grants

The user selects local access. Existing policies remain in `reviewed` mode unless changed explicitly. To allow ordinary GUI executables, including newly installed/updated apps, without per-file grants:

```powershell
python -m agentdesktops.policy --state-dir "$env:LOCALAPPDATA/AgentDesktops/state" mode all_gui
```

This keeps explicit denies and any saved grants. `mode reviewed` restores exact-hash enforcement. No MCP operation changes this policy. Use `allow` to pin an executable in reviewed mode, `deny` for an explicit exclusion, and `list` to inspect the local policy:

```powershell
python -m agentdesktops.policy --state-dir "$env:LOCALAPPDATA/AgentDesktops/state" allow 'C:/path/to/app.exe'
python -m agentdesktops.policy --state-dir "$env:LOCALAPPDATA/AgentDesktops/state" list
python -m agentdesktops.policy --state-dir "$env:LOCALAPPDATA/AgentDesktops/state" deny 'C:/path/to/app.exe'
```

If Python is unavailable, use bundled `versions/<active>/python/python.exe` from that version's working directory. In `all_gui`, executable updates do not need new grants; in `reviewed`, changed hashes require review. Trusted internal fixtures remain tied to their manifests in both modes. Explicit denies win. GUI executable validation, guarded launch, owned windows, same-session/non-elevated targets, private browser profiles and refusal to reuse personal instances remain enforced. App-wide access is not a guarantee of technical compatibility: packaged activation, secure/elevated windows and some capture providers cannot be isolated by this runtime.

## Consent-based Computer Use fallback

On a real AgentDesktops failure, the MCP error contains `fallback.route=computer_use`, `requires_user_consent=true` and a proposed question. These fields are instructions, not an automatic switch. The installed skill and Codex instructions require the agent to explain why it failed and ask whether Computer Use may move the physical mouse/keyboard on the personal desktop for the current activity. Silence or another activity's approval does not count. After affirmative consent, pause/release virtual input and follow the installed Computer Use skill and native approvals. If declined, stop with the blocker. Explicit application denies must be explained, never silently circumvented.

## Lifecycle

Never navigate the user's desktop automatically. Visiting an activity does not pause it; the banner/Escape on that desktop can pause. Release routing when work ends, keeping documents/windows open when required. An empty owned desktop is collected automatically; one containing application windows is preserved. Protected input desktops pause work; unlocking does not automatically resume it. A quarantined native attachment requires saving, releasing and restarting only the affected application.
