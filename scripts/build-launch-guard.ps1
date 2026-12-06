$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$llvmRoot = (Get-ChildItem (Join-Path $projectRoot '.tools/llvm') -Directory | Select-Object -First 1).FullName
$output = Join-Path $projectRoot 'bin/agentdesktops'
New-Item -ItemType Directory -Path $output -Force | Out-Null
foreach ($architecture in @(@('x86_64', '64'), @('i686', '32'))) {
    $compiler = Join-Path $llvmRoot ('bin/' + $architecture[0] + '-w64-mingw32-gcc.exe')
    $minhook = Join-Path $projectRoot 'vendor/minhook-1.3.4'
    $sources = @('src/buffer.c', 'src/hook.c', 'src/trampoline.c', ('src/hde/hde' + $architecture[1] + '.c')) | ForEach-Object { Join-Path $minhook $_ }
    & $compiler '-std=c11' '-O2' '-s' '-shared' '-static' '-Wl,--kill-at' '-DUNICODE' '-D_UNICODE' ('-I' + (Join-Path $minhook 'include')) (Join-Path $projectRoot 'agentdesktops/native/launch_guard.c') @sources '-o' (Join-Path $output ('guard' + $architecture[1] + '.dll')) '-luser32' '-ldwmapi'
    if ($LASTEXITCODE -ne 0) { throw 'Launch guard DLL compilation failed.' }
    & $compiler '-std=c11' '-O2' '-s' '-static' '-municode' '-DUNICODE' '-D_UNICODE' (Join-Path $projectRoot 'agentdesktops/native/guard_host.c') '-o' (Join-Path $output ('guard-host' + $architecture[1] + '.exe')) '-luser32'
    if ($LASTEXITCODE -ne 0) { throw 'Launch guard host compilation failed.' }
    & $compiler '-std=c11' '-O2' '-s' '-static' '-municode' '-DUNICODE' '-D_UNICODE' (Join-Path $projectRoot 'agentdesktops/native/visibility_probe.c') '-o' (Join-Path $output ('visibility-probe' + $architecture[1] + '.exe')) '-luser32' '-lgdi32'
    if ($LASTEXITCODE -ne 0) { throw 'Visibility probe compilation failed.' }
    $probeLibrary = Join-Path $output ('initializer-probe' + $architecture[1] + '.dll')
    $probeImport = Join-Path $output ('initializer-probe' + $architecture[1] + '.a')
    & $compiler '-std=c11' '-O2' '-s' '-shared' '-static' '-DUNICODE' '-D_UNICODE' (Join-Path $projectRoot 'agentdesktops/native/initializer_probe.c') ('-Wl,--out-implib,' + $probeImport) '-o' $probeLibrary
    if ($LASTEXITCODE -ne 0) { throw 'Initializer probe compilation failed.' }
    $tlsSymbol = if ($architecture[1] -eq '64') { '_tls_used' } else { '__tls_used' }
    & $compiler '-std=c11' '-O2' '-s' '-static' '-municode' '-DUNICODE' '-D_UNICODE' ('-Wl,--undefined,' + $tlsSymbol) (Join-Path $projectRoot 'agentdesktops/native/tls_probe.c') $probeImport '-o' (Join-Path $output ('tls-probe' + $architecture[1] + '.exe'))
    if ($LASTEXITCODE -ne 0) { throw 'TLS probe compilation failed.' }
}
'Launch guard built for x64 and x86.'
