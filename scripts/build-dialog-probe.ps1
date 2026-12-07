param([string]$ToolsRoot)
$ErrorActionPreference='Stop'
$projectRoot=Split-Path -Parent $PSScriptRoot
if(-not $ToolsRoot){$ToolsRoot=Join-Path $projectRoot '.tools'}
$compiler=Join-Path (Get-ChildItem (Join-Path $ToolsRoot 'llvm') -Directory | Select-Object -First 1).FullName 'bin/x86_64-w64-mingw32-gcc.exe'
$destination=Join-Path $projectRoot 'bin/agentdesktops/dialog-probe64.exe'
New-Item -ItemType Directory -Path (Split-Path -Parent $destination) -Force | Out-Null
& $compiler '-O2' '-s' '-static' '-mwindows' '-municode' '-Wl,--no-insert-timestamp' (Join-Path $projectRoot 'agentdesktops/native/dialog_probe.c') '-o' $destination '-luser32'
if($LASTEXITCODE -ne 0){throw 'Dialog fixture build failed.'}
