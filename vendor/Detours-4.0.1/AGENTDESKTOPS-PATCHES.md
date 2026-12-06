# Local portability changes

Upstream: Microsoft Detours v4.0.1, copied from the official source ZIP, SHA256 `5ab84eb08fb9befeb16ffd04ca283731b1e0e1e53b1947ce7868d4b9654e43fc`.

The local LLVM MinGW build uses GNU C++14 with Microsoft SEH extensions. Changes preserve behavior: explicitly cast FARPROC to PVOID; forward-declare CImageImportName; move scalar declarations above goto cleanup paths; access OriginalFirstThunk through a named-union compatibility macro when MinGW requests it. No model, Windows mitigation or global toolchain setting changes.

EnumerateModulesInProcess and DetourEnumerateModules advance the initial NULL address as ULONG_PTR before converting it back to a pointer. NULL pointer arithmetic in the upstream expression is undefined C++; LLVM 23 otherwise compiles DetourUpdateProcessWithDll, DetourFindPayloadEx and DetourRestoreAfterWith to unreachable code at -O2. The independent reviewer confirmed that these integer-address corrections restore the real enumeration code.

The private x86 objects use Clang's Windows MSVC target for correct structured SEH, linked through the C/WinAPI ABI. The paired process-heap allocator avoids a dependency on a separately installed C++ runtime. The x64 build uses the GNU target. SEH checks are retained on both architectures.

