# Replacing the original Windows Computer Use runtime

Assessment: 2026-12-06. AgentDesktops is an alternative MCP/client workflow for tested applications, not a transparent replacement for OpenAI's internal runtime. The installed skill selects our route; it does not redirect arbitrary `@oai/sky` calls.

## Evidence and scope

The installed Computer Use plugin's documented `Window2ComputerUseClient` exposes app/window discovery, accessibility trees and element indexes, value replacement, secondary accessibility actions, screenshot IDs and bounded screenshots for related transient UI. Its guidance uses SendInput/UI Automation/Windows.Graphics.Capture and foreground activation. These are local documentation contracts, not claims that every app works.

The public [Computer Use guide](https://learn.chatgpt.com/docs/computer-use) says Windows operates on the active desktop and distinguishes app approvals from filesystem/shell permissions. The [integration recipes](https://developers.openai.com/api/docs/guides/tools-computer-use-integration#use-your-own-ui-tools) support using one's own UI tools. The [SDK driver guide](https://developers.openai.com/api/docs/guides/tools-computer-use-sdk-drivers) concerns API applications; it does not establish a supported driver replacement hook inside the Codex desktop app. No such hook was found in the inspected installed documentation/public sources. This is a scoped finding, not proof that no private integration exists.

## Work still required

| Priority | Gap in the AgentDesktops facade | Acceptance evidence needed |
|---|---|---|
| P0 | A documented integration adapter for the native desktop runtime | Supported extension point or upstream agreement; no binary patching, permission bypass or silent substitution. Custom API-driver support is a separate integration. |
| P0 | App policy and sensitive-action enforcement at the broker boundary | Respect denied apps and administrative constraints; explicit policy decisions and audit records. Current ownership leases authenticate a job, not the native app-approval system. Preserve existing native permissions. |
| P1 | Accessibility tree, indexed elements, `set_value`, secondary actions | Fresh UIA snapshots and safe element invocation inside owned processes/desktops, including stale-element rejection. Underlying upstream features are not equivalent to exposing/qualifying them in this MCP facade. |
| P1 | Complete capture of menus, tooltips, dialogs and GPU-rendered content | Correct window-relative origins/z-order/DPI and image IDs; detect blank/frozen images. PrintWindow remains app-dependent. Chromium rendering flags fix the reproduced background-rendering case, not every capture failure. |
| P1 | Observation-bound action targets and input parity | Reject stale screenshot/index references; qualify multi-click, scroll origin, held keys, IME/Unicode, shortcuts and cross-window drag behavior. Job leases and PID creation tokens do not establish freshness of a visual frame. |
| P1 | App discovery/launch parity and broader compatibility | Packaged apps, single-instance launchers, child dialogs, Office/PDF/editors, multiple monitors and mixed DPI, lock/sleep/resume and Windows build changes. Preserve personal instances; fail closed on unsupported targets. |
| P1 | Sustained concurrency and failure recovery | Hours-long runs, orphan-supervisor/resource cleanup, crash during launch/capture/input, repeated updates and manual observation during typing/dragging. Existing two-minute runs do not establish long-duration reliability. |
| P2 | Distribution and clean-machine reproducibility | Automated pinned native dependency bootstrap, signed executables/update provenance, clean-machine install/update/rollback and support diagnostics with no sensitive payloads. Hosted unit CI cannot prove live desktop behavior. |

## Already demonstrated locally

Native Win+Tab assignment and work titles; background launch/capture/input in Win32 fixtures and Brave; per-job virtual input, leases and chat reconnection; pre-loader child protection and generation-specific process identities; held-input worker-failure quarantine; supervisor recovery; native blue indicator and pause/resume; released-app preservation and delayed empty-desktop collection; portable install/update/uninstall. Regressions covered ordinary Brave launches (not just special test flags) and binary screenshot saving beyond Windows command-line limits.

These are bounded local results on Windows 11 25H2 build 26200.9711. Visual inspection is distinct from delivery acknowledgement. Qualify each app/workflow before calling it supported.

## Boundaries that remain intentional

Win+Tab desktops share a Windows session, audio, user account and filesystem. They are not a VM or security sandbox. UAC/secure desktop and administrative approval bypass are not implementation goals: the original feature also does not authenticate as administrator or approve security/privacy prompts. Quarantined uncommitted native attachments require saving/restarting the affected app. Never clear safety markers to claim successful recovery.
