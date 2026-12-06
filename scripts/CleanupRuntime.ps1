param([Parameter(Mandatory=$true)][string]$InstallRoot, [switch]$Once)
$ErrorActionPreference = 'Stop'
$resolvedRoot = [IO.Path]::GetFullPath($InstallRoot).TrimEnd('\')
$state = Join-Path $resolvedRoot 'state'
$plan = Get-Content -LiteralPath (Join-Path $state 'cleanup-plan.json') -Raw | ConvertFrom-Json
if ($plan.root -ne $resolvedRoot) { throw 'Cleanup root mismatch.' }
do {
    $lock = $null
    try {
        $lock = [IO.File]::Open((Join-Path $state 'maintenance.lock'), 'Open', 'ReadWrite', 'ReadWrite')
        $lock.Lock(0,1)
    } catch { if ($lock) { $lock.Dispose() }; if ($Once) { throw }; Start-Sleep -Seconds 2; continue }
    $pending = 0; $preserved = @(); $directories = @{}; $errors = @()
    try {
        if (Test-Path -LiteralPath (Join-Path $resolvedRoot 'installation.json')) { return }
        foreach ($entry in $plan.files.PSObject.Properties) {
            $target = [IO.Path]::GetFullPath($entry.Name)
            if (-not $target.StartsWith($resolvedRoot + '\', [StringComparison]::OrdinalIgnoreCase)) { throw 'Unsafe cleanup target.' }
            $parent = Split-Path -Parent $target
            $linked = $false
            while ($parent -ne $resolvedRoot) {
                if (-not $parent.StartsWith($resolvedRoot + '\', [StringComparison]::OrdinalIgnoreCase)) { throw 'Unsafe cleanup parent.' }
                $directories[$parent] = $true
                if ((Test-Path -LiteralPath $parent) -and ((Get-Item -LiteralPath $parent -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) { $linked = $true }
                $parent = Split-Path -Parent $parent
            }
            if (-not (Test-Path -LiteralPath $target)) { continue }
            if ($linked -or ((Get-Item -LiteralPath $target -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) { $preserved += $target; continue }
            try {
                # Embedded Python can inherit a PowerShell 7 module path while
                # Windows PowerShell is used here. Hash with the built-in CLR.
                $stream = [IO.File]::OpenRead($target)
                $hasher = [Security.Cryptography.SHA256]::Create()
                try { $actual = [BitConverter]::ToString($hasher.ComputeHash($stream)).Replace('-','') }
                finally { $stream.Dispose(); $hasher.Dispose() }
                if ($actual -ne $entry.Value) { $preserved += $target; continue }
                Remove-Item -LiteralPath $target -Force
            } catch { $pending++; if ($errors.Count -lt 3) { $errors += $_.Exception.Message } }
        }
        foreach ($directory in ($directories.Keys | Sort-Object Length -Descending)) {
            if ((Test-Path -LiteralPath $directory) -and -not (Get-ChildItem -LiteralPath $directory -Force | Select-Object -First 1)) {
                try { Remove-Item -LiteralPath $directory -Force } catch { }
            }
        }
        @{pending=$pending; preserved=$preserved; errors=$errors; finished=($pending -eq 0)} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $state 'cleanup-status.json') -Encoding UTF8
    } finally { $lock.Unlock(0,1); $lock.Dispose() }
    if ($Once -or $pending -eq 0) { break }
    Start-Sleep -Seconds 2
} while ($true)
