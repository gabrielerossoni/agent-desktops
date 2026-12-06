$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$llvmRoot = (Get-ChildItem (Join-Path $projectRoot '.tools/llvm') -Directory | Select-Object -First 1).FullName
$output = Join-Path $projectRoot 'bin/agentdesktops'
$detours = Join-Path $projectRoot 'vendor/Detours-4.0.1/src'
$sources = @('detours.cpp','modules.cpp','disasm.cpp','image.cpp','creatwth.cpp','disolx86.cpp','disolx64.cpp','disolia64.cpp','disolarm.cpp','disolarm64.cpp')
foreach ($architecture in @(@('x86_64','64'), @('i686','32'))) {
    $compiler = Join-Path $llvmRoot ('bin/' + $architecture[0] + '-w64-mingw32-g++.exe')
    $objectsDirectory = Join-Path $projectRoot ('.tools/detours-build/' + $architecture[1])
    New-Item -ItemType Directory -Force -Path $objectsDirectory | Out-Null
    $flags = @('-std=gnu++14','-O2','-fms-extensions','-D_MSC_VER=1930',('-I' + $detours))
    $objectCompiler = $compiler
    $objectFlags = $flags
    if ($architecture[1] -eq '32') {
        # Native Windows SEH x86 requires Clang's MSVC target. All exposed
        # Detours functions use C/WinAPI ABI; private C++ allocations pair below.
        $objectCompiler = Join-Path $llvmRoot 'bin/clang++.exe'
        $objectFlags = @('--target=i686-pc-windows-msvc','-std=gnu++14','-O2','-fms-extensions','-fno-exceptions','-fcheck-new','-D__GNUC__=4','-D__GNUC_MINOR__=2','-D__i386__=1','-D_X86_=1','-D__MINGW32__=1',('-I' + (Join-Path $llvmRoot 'include')),'-include','intrin.h',('-I' + $detours))
    }
    $objects = @()
    foreach ($source in $sources) {
        $object = Join-Path $objectsDirectory ($source + '.o')
        & $objectCompiler @objectFlags '-c' (Join-Path $detours $source) '-o' $object
        if ($LASTEXITCODE -ne 0) { throw ('Detours compilation failed: ' + $source) }
        $objects += $object
    }
    if ($architecture[1] -eq '32') {
        $allocator = Join-Path $objectsDirectory 'allocator.o'
        & $objectCompiler @objectFlags '-c' (Join-Path $projectRoot 'agentdesktops/native/detours_alloc.cpp') '-o' $allocator
        if ($LASTEXITCODE -ne 0) { throw 'Private allocator compilation failed.' }
        $objects += $allocator
    }
    & $compiler @flags '-s' '-static' '-municode' '-Wl,--gc-sections' '-Wl,--no-insert-timestamp' (Join-Path $projectRoot 'agentdesktops/native/import_prepare.cpp') @objects '-lmsvcrt' '-o' (Join-Path $output ('import-prepare' + $architecture[1] + '.exe'))
    if ($LASTEXITCODE -ne 0) { throw 'Import preparation helper link failed.' }
    & $compiler @flags '-s' '-shared' '-static' '-Wl,--kill-at' '-Wl,--gc-sections' '-Wl,--no-insert-timestamp' (Join-Path $projectRoot 'agentdesktops/native/process_gate.cpp') (Join-Path $projectRoot 'agentdesktops/native/process_gate.def') @objects '-lmsvcrt' '-o' (Join-Path $output ('process-gate' + $architecture[1] + '.dll'))
    if ($LASTEXITCODE -ne 0) { throw 'Pre-loader process gate link failed.' }
}
'Pre-loader process gate built for x64 and x86.'
