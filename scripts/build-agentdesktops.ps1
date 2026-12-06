param([switch]$Tests, [switch]$Release)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$env:CARGO_HOME = Join-Path $projectRoot '.tools/cargo'
$env:RUSTUP_HOME = Join-Path $projectRoot '.tools/rustup'
$llvmBin = (Get-ChildItem (Join-Path $projectRoot '.tools/llvm') -Directory | Select-Object -First 1).FullName
$llvmBin = Join-Path $llvmBin 'bin'
$env:PATH = $llvmBin + ';' + (Join-Path $env:CARGO_HOME 'bin') + ';' + $env:PATH
$env:CARGO_TARGET_X86_64_PC_WINDOWS_GNU_LINKER = Join-Path $llvmBin 'x86_64-w64-mingw32-gcc.exe'
$env:RUSTFLAGS = '-C link-self-contained=yes'
$env:CARGO_BUILD_JOBS = '2'
Push-Location $projectRoot
try {
    if ($Tests) {
        & (Join-Path $env:CARGO_HOME 'bin/cargo.exe') test -p mux-windows virtual_desktops --locked
    } elseif ($Release) {
        & (Join-Path $env:CARGO_HOME 'bin/cargo.exe') build -p protoinputmultiplex --release --locked
    } else {
        & (Join-Path $env:CARGO_HOME 'bin/cargo.exe') build -p protoinputmultiplex --locked
    }
    if ($LASTEXITCODE -ne 0) { throw 'AgentDesktops build/check failed. Inspect the preceding compiler output.' }
    if ($Release) { Set-Content -LiteralPath 'target/release/agentdesktops-ready' -Value 'AgentDesktops scoped build' }
} finally { Pop-Location }
