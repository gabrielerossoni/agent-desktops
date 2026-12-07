# Scoped runtime API (0.3)

Use the installed `agent_desktop` MCP tool or the authenticated JavaScript client. Keep one stable work key per independent activity. Never use global input as a fallback.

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

An agent cannot grant itself access. From a trusted local shell, review an executable then pin its current bytes:

```powershell
python -m agentdesktops.policy --state-dir "$env:LOCALAPPDATA/AgentDesktops/state" allow 'C:/path/to/app.exe'
python -m agentdesktops.policy --state-dir "$env:LOCALAPPDATA/AgentDesktops/state" list
python -m agentdesktops.policy --state-dir "$env:LOCALAPPDATA/AgentDesktops/state" deny 'C:/path/to/app.exe'
```

Use the bundled `versions/<active>/python/python.exe` from an installation if Python is unavailable, with the working directory set to that version. Updating an app changes its hash and requires a new reviewed grant. Denies win. Terminal/system/agent-host apps, elevated/UIAccess/cross-session targets, reused non-browser instances and security-disabling launch switches are rejected. Browser profiles are job-private; an existing unowned profile is preserved and refused.

## Lifecycle

Never navigate the user's desktop automatically. Visiting an activity does not pause it; the banner/Escape on that desktop can pause. Release routing when work ends, keeping documents/windows open when required. An empty owned desktop is collected automatically; one containing application windows is preserved. Protected input desktops pause work; unlocking does not automatically resume it. A quarantined native attachment requires saving, releasing and restarting only the affected application.
