$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
& python (Join-Path $projectRoot 'scripts/register_codex.py')
if ($LASTEXITCODE -ne 0) { throw 'Codex MCP registration failed.' }
& codex mcp get agent-desktops --json
if ($LASTEXITCODE -ne 0) { throw 'Codex MCP verification failed.' }
