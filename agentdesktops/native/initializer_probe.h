#include <windows.h>
#include <wchar.h>

static void mark(const wchar_t *suffix) {
    wchar_t path[32768];
    DWORD length=GetEnvironmentVariableW(L"AGENTDESKTOPS_PROBE_MARKER",path,32700);
    if (!length || length>=32700) return;
    lstrcatW(path,suffix);
    HANDLE file=CreateFileW(path,GENERIC_WRITE,FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,NULL,CREATE_ALWAYS,0,NULL);
    if (file!=INVALID_HANDLE_VALUE) { DWORD written;WriteFile(file,"ran",3,&written,NULL);CloseHandle(file); }
}

static void early_child(const wchar_t *key) {
    wchar_t exe[32768],report[32768],command[65536];
    if (!GetEnvironmentVariableW(key,exe,32768)) return;
    SetEnvironmentVariableW(key,NULL);
    if (!GetEnvironmentVariableW(L"AGENTDESKTOPS_PROBE_CHILD_REPORT",report,32768)) return;
    _snwprintf(command,65536,L"\"%ls\" \"%ls\"",exe,report);
    STARTUPINFOW startup={sizeof(startup)};PROCESS_INFORMATION process={0};
    if (CreateProcessW(exe,command,NULL,NULL,FALSE,0,NULL,NULL,&startup,&process)) {
        CloseHandle(process.hThread);CloseHandle(process.hProcess);mark(L".spawned");
    } else mark(L".denied");
}
