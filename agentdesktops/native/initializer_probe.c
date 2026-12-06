#include "initializer_probe.h"
__declspec(dllexport) void AgentDesktopsInitializerProbe(void) {}
BOOL WINAPI DllMain(HINSTANCE module,DWORD reason,LPVOID reserved) {
    (void)module;(void)reserved;
    if (reason==DLL_PROCESS_ATTACH) { mark(L".dll");early_child(L"AGENTDESKTOPS_PROBE_DLL_CHILD"); }
    return TRUE;
}
