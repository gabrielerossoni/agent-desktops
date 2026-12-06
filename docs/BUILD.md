# Source checkout and local build

This is a Windows-first source repository. The existing per-user installation is independent of the source checkout. Moving or cloning source does not install or activate it.

## Fast checks

Use Python3.12+ and Node22+ on Windows:

```powershell
python -m unittest discover -s agentdesktops/tests -p 'test_*.py'
node --test sdk/client.test.mjs
```

These deterministic contracts do not run the live `live_*` suites or install the service. They are the checks used by GitHub CI.

## Native prerequisites

The qualified local build uses Rust1.92.0 GNU and llvm-mingw20261202 UCRT. Scripts expect project-local `CARGO_HOME=.tools/cargo`, `RUSTUP_HOME=.tools/rustup`, LLVM under `.tools/llvm`, the pinned VirtualDesktopAccessor DLL and embedded Python archive under `.tools/downloads`, and the qualified ProtoInput runtime under `.tools/upstream-runtime/runtime`. Archive/binary hashes are recorded in `UPSTREAM.json`; do not execute an unverified download. Toolchains and binaries are intentionally not committed.

Source for ProtoInput, MinHook and Detours is retained with licenses. Prebuilt vendor `.dll/.lib/.a` files are excluded from Git. If rebuilding those upstream components, obtain their matching pinned source archive from `UPSTREAM.json`, verify its SHA256 and restore any required prebuilt SDK inputs locally, or use licensed SDK equivalents. Native bootstrap is currently a documented manual prerequisite; a fresh source clone is not claimed to build the complete portable distribution without it.

After preparing those dependencies:

```powershell
.\scripts\build-agentdesktops.ps1 -Release
.\scripts\build-launch-guard.ps1
.\scripts\build-process-gate.ps1
python scripts/build_release.py
```

The versioned `dist` archive contains Python and the native components, provenance and notices; it excludes private runtime state. Install it following [RELEASE.md](RELEASE.md). The skill source contains `__AGENTDESKTOPS_HOME__`; installation replaces it with the actual installation path. `sdk/runtime.json` is generated locally and never committed.

Live tests use controlled apps/desktops and require local GUI authorization. Do not run them automatically on a shared runner or user desktop. The normal workflow never navigates the user's current desktop. See [RUNTIME_GAPS.md](RUNTIME_GAPS.md) for what remains before general runtime parity.
