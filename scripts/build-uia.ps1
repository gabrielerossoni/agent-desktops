param([string]$ToolsRoot, [string]$TargetDir)
$ErrorActionPreference='Stop'
$projectRoot=Split-Path -Parent $PSScriptRoot
if(-not $ToolsRoot){$ToolsRoot=Join-Path $projectRoot '.tools'}
if(-not $TargetDir){$TargetDir=Join-Path $projectRoot 'target'}
$env:CARGO_HOME=Join-Path $ToolsRoot 'cargo'
$env:RUSTUP_HOME=Join-Path $ToolsRoot 'rustup'
$llvm=Join-Path (Get-ChildItem (Join-Path $ToolsRoot 'llvm') -Directory | Select-Object -First 1).FullName 'bin'
$env:PATH=$llvm+';'+(Join-Path $env:CARGO_HOME 'bin')+';'+$env:PATH
$env:CARGO_TARGET_X86_64_PC_WINDOWS_GNU_LINKER=Join-Path $llvm 'x86_64-w64-mingw32-gcc.exe'
$env:RUSTFLAGS='-C link-self-contained=yes'
$env:CARGO_BUILD_JOBS='2'
Push-Location $projectRoot
try {
    & (Join-Path $env:CARGO_HOME 'bin/cargo.exe') build -p agentdesktops-uia --release --locked --offline --target-dir $TargetDir
    if($LASTEXITCODE -ne 0){throw 'UIA worker build failed.'}
    New-Item -ItemType Directory -Path (Join-Path $projectRoot 'bin/agentdesktops') -Force | Out-Null
    $destination=Join-Path $projectRoot 'bin/agentdesktops/agentdesktops-uia.exe'
    $temporary=$destination+'.'+[guid]::NewGuid().ToString('N')+'.tmp'
    Copy-Item -LiteralPath (Join-Path $TargetDir 'release/agentdesktops-uia.exe') -Destination $temporary
    try {
        for($attempt=0;$attempt -lt 100;$attempt++) {
            try {
                if(Test-Path -LiteralPath $destination){[IO.File]::Replace($temporary,$destination,[System.Management.Automation.Language.NullString]::Value)}else{[IO.File]::Move($temporary,$destination)}
                break
            } catch { if($attempt -eq 99){throw};Start-Sleep -Milliseconds 100 }
        }
    } finally {if(Test-Path -LiteralPath $temporary){Remove-Item -LiteralPath $temporary}}
} finally {Pop-Location}
