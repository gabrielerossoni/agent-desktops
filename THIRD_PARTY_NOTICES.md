# Third-party code

- **ProtoInput** â€” https://github.com/Ilyaki/ProtoInput, pinned at `dd29bf8d22349605d0e1950c1c5dc4893d72670e`. MIT license, copyright (c) 2021 Ilyaki. The complete license is retained at `vendor/ProtoInput/LICENSE`.
- ProtoInput includes other libraries under `vendor/ProtoInput/lib`, including EasyHook, BlackBone, Dear ImGui, OpenXinput, GLEW, and cereal. Preserve their individual license/notice files when redistributing their source or compiled components; the top-level ProtoInput MIT license does not replace those licenses.
- Rust dependencies are recorded in `Cargo.lock`; retain their applicable notices for packaged distributions.
- **rmcp** â€” https://github.com/modelcontextprotocol/rust-sdk, Apache-2.0. The official Rust MCP SDK supplies protocol schemas, negotiation, dispatch and stdio transport.
- **Ouroboros UI** â€” https://github.com/Type-zero-labs/ouroboros-ui, MIT, pinned at `c390d7deffa7955e28b2e3bcb9c22ac0899a261b`, the same snapshot used by OuroForge. Supplies the egui component library, design tokens, Iosevka typography, and Phosphor icons. Preserve its LICENSE, CREDITS.md, and bundled font notices when packaging.

MouseMux is referenced only as the functional product direction. No MouseMux source, binaries, branding, or assets are included.

## Offline OCR code and model assets

- **ocrs 0.12.2 and RTen 0.24.0** â€” https://github.com/robertknight/ocrs and https://github.com/robertknight/rten. Code is MIT OR Apache-2.0; exact Rust dependency resolution is retained in `Cargo.lock`.
- **Ocrs pretrained Latin model weights** â€” Robert Knight (`robertknight`), https://huggingface.co/robertknight/ocrs, pinned revision `df0edd170279ab971b53e094c627255a87e1a503`. The two unmodified `.rten` weights are distributed separately under **CC-BY-SA-4.0**, as declared by the included publisher model card. This is distinct from the OCR code licenses and the application's source license.
- Preserve the complete six-file `assets/ocr` bundle: both models, `MODEL_CARD.md`, `provenance.json`, `LICENSE-CC-BY-SA-4.0.txt`, and `ATTRIBUTION.md`. Provenance records fixed URLs, lengths and SHA-256 hashes. The application verifies model bytes before parsing and never downloads models at runtime. See the bundled `assets/ocr/provenance.json` and `ATTRIBUTION.md` for fixed model identities and attribution.
The OCR word-component adapter is adapted from Ocrs `detection.rs` at commit
`2dbc1f840e47d45630ef6060499138bf597a9f65`, copyright (c) 2023 Ocrs project
contributors, under MIT. Its complete terms are retained in
`crates/protoinputmultiplex/notices/ocrs-MIT.txt`; portable notice staging supplies
`licenses/rust/ocrs-0.12.2/LICENSE-MIT.txt` when the published crate omits them.
The model attribution also credits Google Research's HierText dataset under the
[publisher's model-specific declaration](https://github.com/robertknight/ocrs-models/blob/a63bee16bf0c888e4ce7fe09ad124c83287444ee/LICENSE.md).


## Background desktop native components

- **MinHook v1.3.4** â€” https://github.com/TsudaKageyu/minhook. Copyright (c) 2009-2017 Tsuda Kageyu; BSD-style terms, including bundled HDE notices, are retained in `vendor/minhook-1.3.4/LICENSE.txt`.
- **Microsoft Detours v4.0.1** â€” https://github.com/microsoft/Detours. Copyright Microsoft Corporation, MIT; full license in `vendor/Detours-4.0.1/LICENSE.md`. Local changes are documented in `vendor/Detours-4.0.1/AGENTDESKTOPS-PATCHES.md`.
- **VirtualDesktopAccessor** â€” https://github.com/Ciantic/VirtualDesktopAccessor, pinned at `ceb648849dcc5760a7f4ed223308ffe3de0b51c6`. Copyright (c) 2015-2023 Jari Otto Oskari Pennanen, MIT; full terms in `agentdesktops/vendor/VirtualDesktopAccessor-LICENSE.txt`. Its compiled DLL is not committed.
- **CPython** â€” https://www.python.org/. Portable builds use the official embedded Python distribution pinned in `UPSTREAM.json`. Preserve its included Python Software Foundation license and third-party notices when distributing that runtime; Python binaries are not committed here.

## Scoped UIA/capture helper and build inputs

The independent `agentdesktops-uia` helper uses already locked Rust dependencies, including windows/windows-sys (Microsoft, MIT OR Apache-2.0), png (MIT OR Apache-2.0), serde/serde_json (MIT OR Apache-2.0) and anyhow (MIT OR Apache-2.0), with their transitive dependencies recorded in Cargo.lock. Its PrintWindow implementation adapts this repository's retained MIT-licensed capture code. No proprietary OpenAI plugin implementation or Codex app bytes are included.

The bootstrap manifest records exact download versions/URLs/hashes for Rustup, llvm-mingw, 7-Zip, the upstream native runtime, VirtualDesktopAccessor and embedded Python. These private build tools are not committed or redistributed inside the portable runtime; native runtime components retain their existing notices. The optional public OpenAI JavaScript SDK contract is a development check, not a bundled runtime dependency.

## README stack icons

The local README tiles use unmodified [Skill Icons](https://github.com/tandpfun/skill-icons) SVGs under MIT (copyright (c) 2022 tandpfun); full license and pinned sources are retained under `docs/assets/stack`. The MCP tile is reused from the maintainer's profile asset on request, with its source/hash recorded there. Brand marks remain associated with their respective projects.
