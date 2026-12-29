param(
    [string]$RuntimeDirectory = (Join-Path $env:LOCALAPPDATA 'AgentDesktops'),
    [ValidateSet('json', 'vscode', 'toml', 'server')]
    [string]$Format = 'json'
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
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$server = @{
    command = $launcherPath
    args = @()
    env = @{ AGENTDESKTOPS_STATE_DIR = (Join-Path $runtimePath 'state') }
}
switch ($Format) {
    'toml' {
        '[mcp_servers.agent-desktops]'
        'command = "' + $launcherPath.Replace('\', '\\') + '"'
        'args = []'
        'env = { AGENTDESKTOPS_STATE_DIR = "' + $server.env.AGENTDESKTOPS_STATE_DIR.Replace('\', '\\') + '" }'
    }
    'vscode' {
        $server.type = 'stdio'
        @{ servers = @{ 'agent-desktops' = $server } } | ConvertTo-Json -Depth 5
    }
    'server' { $server | ConvertTo-Json -Depth 5 }
    default { @{ mcpServers = @{ 'agent-desktops' = $server } } | ConvertTo-Json -Depth 5 }
}
