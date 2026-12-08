# AgentDesktops for Codex · 0.3.2

This small local plugin adds a named card, a generated blue desktop icon, composer artwork, Italian starter prompts and a background desktop skill. It reuses the separately installed AgentDesktops runtime and existing MCP registration; it contains no broker, lifecycle hooks, credentials, app grants or duplicate MCP configuration.

From the AgentDesktops source checkout:

```powershell
codex plugin marketplace add ./codex-plugin
codex plugin add agent-desktops@agent-desktops-local
```

The source bundle is self-contained under `codex-plugin/plugins/agent-desktops`. Codex copies this small directory to its plugin cache. Runtime state and browser profiles are outside the plugin. If an already-open Codex app has not refreshed the catalog, restart the app when convenient and find **AgentDesktops** in the Plugins directory. Select it or invoke its `background-desktop` skill.

The runtime must already be installed. Normal use preserves the current desktop, reuses local executable grants and keeps existing Codex model/permission/hook settings. Removing this plugin does not uninstall the runtime; runtime updates do not need to modify the plugin's presentation.

Official format references: [plugin packaging](https://developers.openai.com/plugins/build/plugins), [Codex compatibility manifest](https://github.com/openai/skills/blob/main/skills/.system/plugin-creator/references/plugin-json-spec.md).

## Updating the local plugin

After updating this source checkout, run `codex plugin add agent-desktops@agent-desktops-local` again. Codex installs the declared version in its own cache; reopen the app if an existing catalog has not refreshed. `codex plugin list --marketplace agent-desktops-local` reports the installed version and enabled state.

Plugin **0.3.2** contains the current branding and listing copy. The runtime remains the separately versioned **0.3** installation. Its stable launcher, local app grants, profiles and activity state are independent of this presentation package.
