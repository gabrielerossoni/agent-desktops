#include "initializer_probe.h"
__declspec(dllimport) void AgentDesktopsInitializerProbe(void);
static void NTAPI initialize(PVOID module,DWORD reason,PVOID reserved) {
    (void)module;(void)reserved;
    if (reason==DLL_PROCESS_ATTACH) { mark(L".tls");early_child(L"AGENTDESKTOPS_PROBE_TLS_CHILD"); }
}
PIMAGE_TLS_CALLBACK probe_callback __attribute__((section(".CRT$XLB"),used))=initialize;
int wmain(void) {
    AgentDesktopsInitializerProbe();mark(L".main");Sleep(15000);return 0;
}
