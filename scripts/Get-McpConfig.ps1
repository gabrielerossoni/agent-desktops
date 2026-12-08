param(
    [string]$RuntimeDirectory = (Join-Path $env:LOCALAPPDATA 'AgentDesktops')
)
$ErrorActionPreference = 'Stop'
$runtimePath = (Resolve-Path -LiteralPath $RuntimeDirectory).Path
$launcherPath = Join-Path $runtimePath 'AgentDesktops.exe'
if (!(Test-Path -LiteralPath $launcherPath -PathType Leaf) -or
    !(Test-Path -LiteralPath (Join-Path $runtimePath 'installation.json') -PathType Leaf) -or
    !(Test-Path -LiteralPath (Join-Path $runtimePath 'active.json') -PathType Leaf)) {
    throw 'Select an activated AgentDesktops installation; first install the verified runtime with --manage install --integration mcp.'
}
# Print configuration only. Never edit a client, start a process or grant apps.
@{ mcpServers = @{ 'agent-desktops' = @{
    command = $launcherPath
    args = @()
    env = @{ AGENTDESKTOPS_STATE_DIR = (Join-Path $runtimePath 'state') }
} } } | ConvertTo-Json -Depth 5
