# Install AgentDesktops with your agent

AgentDesktops is an **experimental Windows x64 runtime** for background GUI automation on native Win+Tab desktops. It exposes a local MCP stdio server and a portable Agent Skill. Your agent needs access to the same interactive Windows session; a cloud-only chat cannot operate your PC by installing a Markdown file.

## Downloads

[Open releases](https://github.com/gabrielerossoni/agent-desktops/releases) · [Windows runtime v0.4.0](https://github.com/gabrielerossoni/agent-desktops/releases/download/v0.4.0/AgentDesktops-windows-x64.zip) · [Agent Skill v0.4.0](https://github.com/gabrielerossoni/agent-desktops/releases/download/v0.4.0/agent-desktops-skill.zip) · [SHA256SUMS](https://github.com/gabrielerossoni/agent-desktops/releases/download/v0.4.0/SHA256SUMS) · [Machine-readable install manifest](https://github.com/gabrielerossoni/agent-desktops/releases/download/v0.4.0/install-manifest.json)

While the repository is private, these require an authorized GitHub account. A 404 may mean you lack access; never invent a successful download. The links become available to everyone only after public publication. Releases are experimental, not universal app compatibility certification.

| File | Purpose |
| --- | --- |
| `AgentDesktops-windows-x64.zip` | Native runtime, embedded Python, SDKs, skill, licenses and corresponding source |
| `agent-desktops-skill.zip` | Small, standard `agent-desktops/SKILL.md` directory and its license; **runtime not included** |
| `install-manifest.json` | Versioned asset URLs, SHA256 hashes, platform and qualification scope |
| GitHub's automatic source ZIP | Source code; **not a ready-to-run Windows download** |

## 1. Download, check and extract

Download the runtime, `SHA256SUMS` and `install-manifest.json` from the **same versioned release**. Compare the archive's SHA256 to the exact filename entry in `SHA256SUMS`:

```powershell
Get-FileHash -Algorithm SHA256 .\AgentDesktops-windows-x64.zip
Get-Content .\SHA256SUMS
```

Stop on a mismatch. Checksums prove matching bytes, not publisher identity or absence of malware. These builds are not publisher-signed. Read [trust and scan scope](docs/TRUST.md).

Extract into a user-writable staging folder. Activation copies the verified components into a stable installation root; the client references that installation, so the extracted staging folder can be removed afterward. From the extracted folder, verify every manifest-listed runtime file:

```powershell
.\AgentDesktops.exe --manage verify | Out-Host
```

The reply must contain `verified`, with no error. Do not execute files from an unverified/mismatched archive or weaken Windows protections. No administrator access is required.

## 2. Activate the runtime and connect your MCP client

Activate the verified runtime without registering it in any agent:

```powershell
.\AgentDesktops.exe --manage install --integration mcp | Out-Host
```

This installs versioned components under `%LOCALAPPDATA%\AgentDesktops`, with state under `state`. It does not write Codex, Claude or other client settings and does not add a Startup entry. The existing Codex installation mode remains the default when `--integration mcp` is omitted; always specify the flag for a new client-neutral installation. If AgentDesktops is already managed by Codex, reuse its installed server rather than changing the integration mode. Generate the configuration:


```powershell
.\Get-McpConfig.ps1
```

Starting with runtime 0.4.1, choose the output that matches your local client. The 0.4.0 download supports the first command only.

| Client settings | Command |
| --- | --- |
| JSON with an `mcpServers` object | `.\Get-McpConfig.ps1` |
| [VS Code mcp.json](https://code.visualstudio.com/docs/agents/reference/mcp-configuration) | `.\Get-McpConfig.ps1 -Format vscode` |
| [Codex config.toml](https://developers.openai.com/codex/mcp/) | `.\Get-McpConfig.ps1 -Format toml` |
| Client requesting just the server object | `.\Get-McpConfig.ps1 -Format server` |

Merge the entry into your existing settings once. Skip it if the managed installer already registered the server. Use a Windows-side client process with access to the launcher. Paths in this output refer to the local machine. For clients without thread metadata, use a unique `activity` and keep the returned `lease` for subsequent calls. Reserve `work_key` for clients that forward `_meta.threadId`.

This prints JSON with an absolute `command`, empty `args`, and `AGENTDESKTOPS_STATE_DIR` pointing to the installation's `state` directory. It does not start apps or edit settings. Import the `agent-desktops` server into your chosen client's MCP settings, preserving other servers. Most JSON clients use `mcpServers`; clients with TOML or another wrapper need the same command/args/env fields in their own format. Do not paste the wrapper blindly into another format. Follow your client's current MCP documentation and native trust prompts.

The server starts lazily at the first MCP call, without a foreground management window. Keep a single installed broker/state directory for multiple clients; use a distinct activity and lease for each job. With a custom installation `--root`, pass that absolute root as `Get-McpConfig.ps1 -RuntimeDirectory <root>`. Do not override the generated state path: maintenance and recovery use the installation's state directory.

Example generated configuration (replace the paths with your actual directory):

```json
{
  "mcpServers": {
    "agent-desktops": {
      "command": "C:\\path\\AgentDesktops\\AgentDesktops.exe",
      "args": [],
      "env": { "AGENTDESKTOPS_STATE_DIR": "C:\\path\\AgentDesktops\\state" }
    }
  }
}
```

**Client scope:** Codex is locally exercised; other local MCP/Agent Skills clients (for example Claude Code, Cursor, Gemini CLI, GitHub Copilot and OpenCode) are integration candidates, not a passed client-by-client test matrix. Client extensions, supported transports and Windows support vary. No agent-specific API key is required by AgentDesktops; your chosen model/client may have its own costs.

## 3. Add the Agent Skill

For clients supported by the [open Skills CLI](https://github.com/vercel-labs/skills), install the selected skill to the agents you choose:

```powershell
npx skills add gabrielerossoni/agent-desktops@v0.4.0 --skill agent-desktops
```

Review the CLI's agent selection and security results. This installs instructions; it does not install or register the native runtime. Do not disable audits to force installation. The public-repository command requires public publication (or working private-repository authentication).

Without Node.js or a Skills CLI, extract `agent-desktops-skill.zip` and copy its `agent-desktops` directory into your client's documented skills directory. Agent Skills paths differ among clients. If a client has no skill support, load `SKILL.md` as explicit local instructions and connect the MCP server yourself. Never overwrite an existing customized skill without reviewing the difference.

## 4. Verify before the first task

Ask the agent to call `agent_desktop` with `{"operation":"capabilities"}`. This checks the actual MCP route without creating a desktop. The response must be successful and describe background operation. Then use `list_apps`. The local `all_gui` mode permits ordinary GUI executables and app updates without individual hash grants; `reviewed` mode retains exact-hash grants. Choose your mode through the [local application policy](docs/RUNTIME_API.md#local-application-grants); MCP cannot change it. If isolation/capture/control is unavailable, the agent explains the failure and asks for explicit permission before native Computer Use controls your personal desktop.

For a GUI test use a disposable, supported app/document. Observe its actual contents before typing. Stop on a blank capture, ownership error or uncertain input; keep your personal desktop unchanged. Retain the activity and lease. Visiting the activity with Win+Tab does not pause it. Release preserves open apps/documents, and an owned empty desktop is collected once its apps close.

## Copy this request to an agent

> Install AgentDesktops from https://github.com/gabrielerossoni/agent-desktops for this local Windows client. Read INSTALL.md and the release trust notes. Download the versioned Windows runtime and Agent Skill, verify SHA256SUMS and the runtime manifest, then connect its MCP stdio server using an absolute path. Preserve my other settings and native approvals. Install the skill only for the client I am using. Check `capabilities` without launching any app or changing my desktop. Report the installed version, paths and actual result; stop if access, platform or verification fails.

## Updates and removal

**Client-neutral MCP installation:** release all active jobs first, then install from the next verified archive using the same `--root` and `--integration mcp`. Previous versions are retained; `--manage rollback` preserves the recorded integration mode and state. Updates refuse active/paused jobs. The launcher path stays stable, so client settings do not need updating. For removal, remove the server/skill from your chosen client and use `Uninstall.ps1`; executable cleanup is limited to known hashes and preserves profiles, documents and state. Settings installed manually in other clients cannot be removed automatically. Do not delete saved state unless you intend to delete its profiles and records.

**Codex managed install (optional):** `AgentDesktops.exe --manage install --start` registers Codex, adds the stable SDK and startup service. Its updates, transactional rollback and `Uninstall.ps1` are described in [managed runtime operations](docs/RELEASE.md). Do not mix the portable and managed installation paths accidentally. Both installation modes share the same transaction, maintenance lock and safe cleanup. The optional [Codex presentation plugin](codex-plugin/README.md) adds its icon and starter prompts.
