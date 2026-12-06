param([switch]$Live, [switch]$VisitDesktops)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$evidence = Join-Path $projectRoot 'data/agentdesktops/acceptance'
$previousVisitSetting = $env:AGENTDESKTOPS_TEST_VISIT_DESKTOPS
$env:AGENTDESKTOPS_TEST_VISIT_DESKTOPS = if ($VisitDesktops) { '1' } else { '0' }
Push-Location $projectRoot
try {
    & python -m unittest discover -s agentdesktops/tests -p 'test_*.py'
    if ($LASTEXITCODE -ne 0) { throw 'Unit tests failed.' }
    & python scripts/register_codex.py --check
    if ($LASTEXITCODE -ne 0) { throw 'Codex integration check failed.' }
    if ($Live) {
        foreach ($test in @('live_visibility', 'live_children', 'live_smoke', 'live_browser', 'live_recovery', 'live_boundary', 'live_worker_failure', 'live_indicator', 'live_mcp')) {
            $log = Join-Path $evidence ($test + '.log')
            & python -m ('agentdesktops.tests.' + $test) *> $log
            if ($LASTEXITCODE -ne 0) {
                Get-Content -LiteralPath $log -Tail 30
                throw ($test + ' failed. Full log: ' + $log)
            }
            Write-Output ($test + ': passed')
        }
    }
} finally {
    $env:AGENTDESKTOPS_TEST_VISIT_DESKTOPS = $previousVisitSetting
    Pop-Location
}
