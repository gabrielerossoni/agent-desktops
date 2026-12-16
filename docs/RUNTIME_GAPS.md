# Runtime integration and remaining qualification

Assessment: 2026-12-07. Version 0.3 implements a separate MCP workflow, a window client and a public OpenAI ComputerDriver. It does not redirect Codex's internal `@oai/sky` calls.

## Implemented and exercised

| Area | Implementation | Evidence and limits |
|---|---|---|
| Accessibility | Isolated native UIA3 worker; bounded Control View tree, indexed elements, document/selection text, SetValue and Invoke/Toggle/Select/Expand/Collapse/Scroll patterns | Win32 edit and owned dialog, plus a real Brave page through the authenticated chat client. Password nodes are redacted and cannot be invoked. Providers can still omit or hang on controls. |
| Observation references | Short-lived frame IDs bound to HWND, process creation, window generation and client geometry; cache invalidated after changes | Tests reject stale/recycled targets. Workers recheck identity. These references cannot guarantee unchanged application contents after capture. |
| Capture | Scoped PrintWindow, WGC fallback and explicit WGC; client origins, DPI, z-order, hashes, uniform-image diagnostics and ownership-related windows | Inactive Win32 and Brave content, plus two separate dialog frames. A personal-desktop Computer Use fallback requires explicit user consent. Menus/tooltips represented as excluded toolwindows, minimized surfaces, protected video and some GPU providers remain unqualified. An unchanged hash is not proof of a frozen app. |
| Input | Virtual pointer/keyboard, held modifiers, multi-click, bounded drag paths, both scroll axes and key aliases | Native two-job fixture and actual Brave typing/clicking. No global SendInput. IME composition, cross-process drag/drop and every application shortcut are not generally qualified. |
| Application policy | User-selected all_gui access or exact executable hash grants, explicit denies, GUI checks, non-elevated same-session targets, private browser profiles and refusal of existing non-browser instances | Enforced before launch/input; read-only app discovery. MCP cannot grant access. This local policy does not inherit Codex's native approvals or recognize every sensitive transaction inside an allowed app. |
| Session boundary | Protected/unavailable input desktop blocks launches/input and pauses observations; resume is explicit | Deterministic contract tests. Real lock/sleep/resume and mixed-monitor hardware qualification remain separate. No unlocking or administrator prompt bypass. |
| Integration | Authenticated chat client, window-shaped facade, public structural ComputerDriver | Real browser actions through all three routes; OpenAI SDK 7.33.0 contract including safety decline and cancellation. The SDK test makes no API/model call. |
| Distribution | Pinned dependency downloads, integrity receipts, manifest verification, corresponding source, transactional SDK wrappers and rollback | Bootstrap and local release tests; unsigned binaries. CI builds the new worker separately from GUI qualification. |

Native Win+Tab assignment, descriptive names, background launch guards, virtual input, per-job leases, pause/resume, blue indicator, quarantine/recovery and delayed collection of owned empty desktops remain in place. Releasing a job preserves applications; a nonempty desktop is retained until its windows close.

## External integration boundary

The installed original Computer Use package declares a proprietary license. Its documented window contract informed an independent adapter; its implementation and app archive are not redistributed or patched.

The public [custom-driver guide](https://developers.openai.com/api/docs/guides/tools-computer-use-sdk-drivers) supports API applications. The [own-UI-tools integration](https://developers.openai.com/api/docs/guides/tools-computer-use-integration#use-your-own-ui-tools) supports a separate tool loop. Neither establishes a supported native Codex desktop replacement hook. The [Computer Use guide](https://learn.chatgpt.com/docs/computer-use) also distinguishes application approvals from shell/filesystem permissions.

A read-only static analysis of the installed Codex app was partial because of resource limits and unpacked-native integrity contradictions. It established no supported hook; it cannot prove the absence of a private interface. No app files or native permissions were modified. Transparent substitution needs a documented upstream extension point or upstream cooperation.

## Remaining release gates

- An externally trusted code-signing identity and signing/release process. A SHA manifest verifies package consistency, not publisher identity.
- Clean-machine and additional Windows-build qualification, including real lock/sleep, monitor/DPI transitions, packaged/single-instance apps, Office/PDF/editors, menus and long-running user workflows.
- If exposed to third-party agents: a separately reviewed sensitive-action approval layer and stronger account/process isolation. Native Win+Tab shares user files, audio and session; ownership checks are not a security sandbox against malicious code.

Passing fixture tests or building a helper does not establish universal application compatibility or a supported replacement of the proprietary runtime.
