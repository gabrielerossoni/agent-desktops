# Security policy

## Reporting a vulnerability

Use **Security â†’ Report a vulnerability** or the [private advisory form](https://github.com/gabrielerossoni/agent-desktops/security/advisories/new) when private reporting is enabled. Do not put credentials, exploit details, raw desktop captures or personal logs in public issues or pull requests.

Enable private reporting as part of the public launch and verify it before inviting external reports. While it is unavailable, use [Discussions](https://github.com/gabrielerossoni/agent-desktops/discussions) only to request a private reporting channel, without including sensitive details. There is no guaranteed response time or paid support commitment.

Include the affected commit/runtime version, Windows build, the narrowest reproduction, expected boundary, observed impact and redacted evidence. Test only applications, accounts and systems you own or are authorized to assess.

## Supported versions

Security fixes target the latest source on `main` and the current 0.3 runtime/plugin line. Older snapshots are not guaranteed backports. An experimental version is not a claim of production suitability.

## System and scope

AgentDesktops is a local Windows GUI automation runtime. The Python broker, authenticated local transports, native launch/process guards, virtual-input engine, UIA/capture worker, installed client, plugin packaging and release/update code form its review scope. Vendored components remain in scope when a defect is reachable through this product; their licenses and provenance remain intact.

Relevant source boundaries include `agentdesktops/`, `crates/agentdesktops-uia/`, `crates/mux-windows/`, `crates/protoinputmultiplex/`, `sdk/`, `scripts/`, `packaging/` and `codex-plugin/`.

## Threat model and trust boundaries

The Windows account, kernel and deliberately granted application executables are trusted local prerequisites. Local transport authentication, chat/work-item leases, app grants and process/window identity checks are meaningful boundaries. Tool arguments, app content, accessibility providers, child processes, downloaded build inputs and update packages must be treated as potentially hostile or unreliable.

Win+Tab desktops share the account, filesystem, audio and session. They are not a VM or a containment boundary against malicious code already running as the same user. That limitation does not excuse unintended global input, cross-job targeting or bypasses of documented policy.

## Required security properties

- Authenticate local transport requests and keep each activity bound to its retained lease.
- Authorize exact executables and validate ownership, process creation and fresh window/frame identities before effects.
- Keep GUI effects inside the assigned activity. Never fall back to global input or personal apps/profiles after a failure.
- Preserve browser sandboxing and app grants. Reject unsupported elevated, UIAccess, cross-session and protected-desktop targets.
- Bound parsing/capture/automation work. Redact password controls and avoid logging typed content, screenshots, tokens or personal configuration.
- Preserve quarantine and explicit-resume behavior after uncertain native attachment or delivery.
- Verify downloaded/package bytes and prevent traversal or unsafe links. Updates and removal must preserve user files and unrelated configuration.
- Keep GitHub workflows least-privileged. Never run fork code through `pull_request_target`, give it deployment/admin secrets, or run it on a personal self-hosted desktop.

## Reportable findings

Reachable authentication/policy bypasses, cross-activity effects, unintended global input, credential disclosure, unsafe native process/handle use, package/update tampering and corruption of user-owned data are reportable. Explain prerequisites and actual impact; a scanner match alone is not evidence of exploitation.

Expected same-account access, lack of VM-style isolation, unsupported UAC automation and missing compatibility with an arbitrary app are documented limitations. They do not exclude an exploit that breaks a separate documented guarantee. No vulnerability class or vendored directory is blanket-excluded.

## Known limitations

Native runtime substitution, publisher code signing and broader Windows/app/hardware qualification remain open gates; see [runtime boundaries](docs/RUNTIME_GAPS.md). Secret scans, dependency alerts, CI and CodeQL are complementary checks, not a complete security audit. CodeQL covers Python/JavaScript here; native Rust/C/C++ requires its own review.
