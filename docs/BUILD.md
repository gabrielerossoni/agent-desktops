# Source checkout and local build

This is a Windows-first source repository. The existing per-user installation is independent of the source checkout. Moving or cloning source does not install or activate it.

## Fast checks

Use Python3.12+ and Node22+ on Windows:

```powershell
python -m unittest discover -s agentdesktops/tests -p 'test_*.py'
node --test sdk/client.test.mjs sdk/window-client.test.mjs
```

These deterministic contracts do not run the live GUI suites or install the service. CI also compiles the native UIA/capture worker with pinned Rust 1.92.0. The optional official SDK contract makes no API/model call:

```powershell
npm install --prefix .tools/api-sdk-check --ignore-scripts --no-audit --no-fund openai@7.33.0
node scripts/verify-sdk-contract.mjs
```

## Native prerequisites

The qualified local build uses Rust1.92.0 GNU and llvm-mingw20261202 UCRT. Scripts expect project-local `CARGO_HOME=.tools/cargo`, `RUSTUP_HOME=.tools/rustup`, LLVM under `.tools/llvm`, the pinned VirtualDesktopAccessor DLL and embedded Python archive under `.tools/downloads`, and the qualified ProtoInput runtime under `.tools/upstream-runtime/runtime`. Archive/binary hashes are recorded in `UPSTREAM.json`; do not execute an unverified download. Toolchains and binaries are intentionally not committed.

Prepare pinned downloads and private tools without changing global PATH or user Rust installations:

```powershell
python -m agentdesktops.bootstrap
```

`packaging/native-dependencies.json` records exact URLs/hashes. Downloads are checked before extraction/execution. The upstream portable NSIS archive is extracted by verified 7-Zip, not installed. Existing modified native inputs are preserved and refused. `--verify-downloads` checks only archives; `--skip-rust` prepares native inputs without installing Rust. A tools directory override must remain inside this checkout. Network is needed for downloads and the initial Rust registry cache.

Source for ProtoInput, MinHook and Detours is retained with licenses. Prebuilt vendor `.dll/.lib/.a` files are excluded from Git. The bootstrap prepares the pinned upstream native runtime. Rebuilding every vendor DLL from source still requires matching licensed SDK inputs and its own qualification; this is distinct from preparing the distribution's pinned inputs.

After preparing those dependencies:

```powershell
.\scripts\build-agentdesktops.ps1 -Release
.\scripts\build-launch-guard.ps1
.\scripts\build-process-gate.ps1
.\scripts\build-uia.ps1
.\scripts\build-dialog-probe.ps1
python scripts/build_release.py
```

The versioned `dist` archive contains Python and the native components, provenance and notices; it excludes private runtime state. Install it following [RELEASE.md](RELEASE.md). The skill is agent-neutral and connects through MCP; the Codex installer remains optional. `sdk/runtime.json` is generated locally and never committed.

The helper build is offline once its locked crates are cached. For the first cache fill, use the same private Cargo/Rustup environment and `cargo fetch --locked`. `build-uia.ps1 -ToolsRoot <tools> -TargetDir <target>` supports isolated qualification; `AGENTDESKTOPS_BUILD_TOOLS` selects the package compiler/Python cache without changing source paths. Packaging rejects linked files and common credential/profile/database artifacts, and verifies the embedded Python SHA. Manifests do not replace publisher signing.

Live tests use controlled apps/desktops and require local GUI authorization. Do not run them automatically on a shared runner or user desktop. The normal workflow never navigates the user's current desktop. See [RUNTIME_GAPS.md](RUNTIME_GAPS.md) for what remains before general runtime parity.

## User-facing downloads

Build from a checkout with all intended files tracked. The packager reads working tree bytes for tracked source paths, omits ignored local binaries and selects native helpers by name. When building from an exported tree without Git metadata, use a clean source archive. Review the resulting files before distribution.

After packaging the runtime and scanning the final skill directory, build release attachments:

```powershell
python scripts/check_skill_evidence.py
python -m scripts.package_downloads --runtime dist/AgentDesktops-<version> --output dist/downloads-0.4.1-rc.3 --tag v0.4.1-rc.3
```

This creates a runtime ZIP, a small standard Agent Skill ZIP, a machine-readable install manifest and SHA256SUMS. Existing output assets are never overwritten. Only manifest-listed runtime files are included; local state and extra files are excluded. The scan evidence must match the exact shipped skill bytes.

For an isolated source worktree, `AGENTDESKTOPS_BUILD_TOOLS` selects an existing compiler/cache directory and `AGENTDESKTOPS_BUILD_NATIVE` selects a prepared native-assets checkout. Native assets must be built from matching native source and Cargo.lock before packaging. The latter is a build-time override only; it never changes the installed runtime.

## Publisher signing and live qualification

For a signed build, set `AGENTDESKTOPS_SIGNER` to the thumbprint of your trusted Windows code signing certificate with a private key and `AGENTDESKTOPS_TIMESTAMP_URL` to your provider's timestamp service before running `python scripts/build_release.py`. The build signs staged copies of the launcher, engine and project helpers, then validates the signer and timestamp before hashing. The vendor binaries retain their original bytes. With no signer configured, the build produces an unsigned experimental candidate. A signed executable alone does not authenticate the entire ZIP.

Extract the final ZIP in a fresh short path, verify it, and run from the source checkout in an unlocked Windows test session with Python, Node and Brave installed. The suite uses a temporary installation and a separate browser profile. It stops only the isolated test broker to test crash recovery. The current desktop stays selected.

```powershell
python -m agentdesktops.tests.live_package dist/extracted --suite
```

Keep the printed report with the tested build. It identifies the manifest and each result. Keep detailed logs, captures, profiles and activity identifiers private. A failure stops the suite. Check its log before rerunning. Repeat after any change to the binaries, including signing. Use a fresh extraction for each machine.
