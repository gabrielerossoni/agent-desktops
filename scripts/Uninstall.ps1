param([string]$InstallRoot = (Join-Path $env:LOCALAPPDATA 'AgentDesktops'), [string]$ProfileHome = $env:USERPROFILE)
$ErrorActionPreference = 'Stop'
$resolvedRoot = (Resolve-Path -LiteralPath $InstallRoot).Path
if (-not (Test-Path -LiteralPath (Join-Path $resolvedRoot 'installation.json'))) { throw 'No AgentDesktops installation record.' }
$operation = Start-Process -FilePath (Join-Path $resolvedRoot 'AgentDesktops.exe') -ArgumentList @('--manage', 'uninstall', '--root', ('"' + $resolvedRoot + '"'), '--home', ('"' + $ProfileHome + '"')) -WindowStyle Hidden -PassThru -Wait
if ($operation.ExitCode -ne 0) { throw 'Unregistration failed. Runtime and data were preserved.' }
$cleaner = Join-Path $resolvedRoot 'state/CleanupRuntime.ps1'
& $cleaner -InstallRoot $resolvedRoot -Once
$status = Get-Content -LiteralPath (Join-Path $resolvedRoot 'state/cleanup-status.json') -Raw | ConvertFrom-Json
if ($status.pending -gt 0) {
    Start-Process -FilePath 'powershell.exe' -ArgumentList @('-NoProfile','-NonInteractive','-File',('"' + $cleaner + '"'),'-InstallRoot',('"' + $resolvedRoot + '"')) -WindowStyle Hidden | Out-Null
    Write-Output 'Unregistered. Locked runtime files will be removed automatically when released applications close.'
} else { Write-Output 'Runtime removed. Documents, profiles, state and configuration backups were preserved.' }
