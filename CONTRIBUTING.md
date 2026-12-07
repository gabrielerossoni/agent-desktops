# Contributing to AgentDesktops

Start with [the README](README.md), [build instructions](docs/BUILD.md) and [runtime boundaries](docs/RUNTIME_GAPS.md). Use [Discussions](https://github.com/gabrielerossoni/agent-desktops/discussions) for usage questions or design proposals, and issue forms for reproducible bugs or concrete feature requests. Report vulnerabilities through [SECURITY.md](SECURITY.md).

## Before changing code

Keep changes focused and explain the user-visible trigger and expected behavior. Discuss major runtime changes before investing in an implementation. Preserve upstream licenses, pinned provenance and existing user configuration.

A native Win+Tab desktop is a work boundary, not a security sandbox. The core product requirement is that background work does not interrupt the user's own desktop. Compatibility claims need evidence from the named app/Windows build.

## Development and validation

Use a feature branch and a pull request against `main`. Python 3.12+ and Node 22+ run contracts:

```powershell
python -m unittest discover -s agentdesktops/tests -p 'test_*.py'
node --test sdk/client.test.mjs sdk/window-client.test.mjs
python scripts/check_repository.py
python scripts/check_secrets.py
```

The secret check downloads a pinned, checksum-verified Gitleaks binary and scans all available Git history. Use `git fetch --unshallow` when working from a shallow checkout. Native builds use the pinned toolchain in [BUILD.md](docs/BUILD.md).

Live GUI tests are separate from CI. Run only on an authorized interactive Windows session, with owned test apps/profiles and reversible fixture files. Record Windows/app versions, foreground/desktop continuity, observed results and cleanup. Stop on uncertain delivery; never repeat input blindly or adopt a personal instance.

## Pull requests

Explain the problem and resulting behavior, list meaningful validation, and disclose material limitations. Include a focused regression check for meaningful logic changes; documentation-only edits need appropriate link/render validation. Screenshots must be synthetic or sanitized and relevant.

CI checks and resolved conversations are required. Squash merges keep `main` linear; direct pushes, force-pushes and deletion are blocked. The sole maintainer can merge their own passing PR: independent approval is not mandatory until another maintainer is available. CODEOWNERS routes review requests and does not replace CI or review judgment.

## Publication hygiene

Do not commit runtime state, profiles, credentials, config backups, local SDK discovery, toolchains, binaries or raw GUI captures. Keep test secrets obviously synthetic. Do not broadly exclude directories/rules to silence a secret detector: any exception needs a specific reviewed explanation. Existing Gitleaks exceptions are exact historical fingerprints for three public/test constants.

Update documentation, manifests and applicable notices with the change. Third-party additions require source/version/license provenance and review. Runtime/plugin versions are independent; do not imply that changing a plugin image changes the native engine.

## Conduct

Follow [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md). Maintainers prioritize reproducible problems and clear, bounded contributions; support and response times are best effort.
