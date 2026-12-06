#include "launch_guard.h"
#include <wchar.h>
#include <stdlib.h>

typedef HANDLE (WINAPI *Start)(DWORD, DWORD);
typedef void (WINAPI *Stop)(HANDLE);

typedef struct { DWORD pid; DWORD cookie; UINT message; } ReleaseScope;

static BOOL CALLBACK release_pending(HWND hwnd, LPARAM parameter) {
    ReleaseScope *scope = (ReleaseScope *)parameter;
    DWORD pid = 0;
    GetWindowThreadProcessId(hwnd, &pid);
    if (pid == scope->pid && ((UINT_PTR)GetPropW(hwnd, PROP_COOKIE) == scope->cookie
            || (UINT_PTR)GetPropW(hwnd, PROP_ASSIGNED) == scope->cookie)) {
        DWORD_PTR result = 0;
        /* An unassigned visible window must never escape on supervisor shutdown. */
        if ((UINT_PTR)GetPropW(hwnd, PROP_COOKIE) == scope->cookie && IsWindowVisible(hwnd))
            ShowWindow(hwnd, SW_HIDE);
        if ((UINT_PTR)GetPropW(hwnd, PROP_COOKIE) == scope->cookie)
            SendMessageTimeoutW(hwnd, scope->message, scope->cookie, 0, SMTO_ABORTIFHUNG | SMTO_BLOCK, 500, &result);
        SendMessageTimeoutW(hwnd, RegisterWindowMessageW(GUARD_DETACH), scope->cookie, 0, SMTO_ABORTIFHUNG | SMTO_BLOCK, 500, &result);
    }
    return TRUE;
}

int wmain(int argc, wchar_t **argv) {
    if (argc != 7) return 2;
    DWORD pid = wcstoul(argv[1], NULL, 10);
    DWORD thread = wcstoul(argv[2], NULL, 10);
    HANDLE target = OpenProcess(SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION, FALSE, pid);
    HANDLE ready = OpenEventW(EVENT_MODIFY_STATE, FALSE, argv[4]);
    HANDLE stopped = OpenEventW(SYNCHRONIZE, FALSE, argv[5]);
    HANDLE parent = OpenProcess(SYNCHRONIZE, FALSE, wcstoul(argv[6], NULL, 10));
    HMODULE library = LoadLibraryW(argv[3]);
    if (!target || !ready || !stopped || !parent || !library) return 3;
    Start start = (Start)GetProcAddress(library, "GuardStart");
    Stop stop = (Stop)GetProcAddress(library, "GuardStop");
    if (!start || !stop) return 4;
    HANDLE hooks = start(pid, thread);
    if (!hooks) return 5;
    SetEvent(ready);
    /* A lost supervisor must not turn visibility protection off. Keep the
       process-local hooks until explicit stop or target exit. */
    HANDLE handles[] = {stopped, target};
    for (;;) {
        DWORD result = MsgWaitForMultipleObjects(2, handles, FALSE, INFINITE, QS_ALLINPUT);
        if (result >= WAIT_OBJECT_0 && result < WAIT_OBJECT_0 + 2) break;
        if (result != WAIT_OBJECT_0 + 2) break;
        MSG message;
        while (PeekMessageW(&message, NULL, 0, 0, PM_REMOVE)) {
            TranslateMessage(&message);
            DispatchMessageW(&message);
        }
    }
    wchar_t mapping_name[160];
    if (!guard_mapping_name(mapping_name,160,target,pid)) return 6;
    HANDLE mapping = OpenFileMappingW(FILE_MAP_WRITE | FILE_MAP_READ, FALSE, mapping_name);
    GuardConfig *config = mapping ? (GuardConfig *)MapViewOfFile(mapping, FILE_MAP_WRITE | FILE_MAP_READ, 0, 0, sizeof(GuardConfig)) : NULL;
    if (config && config->magic == GUARD_MAGIC && config->pid == pid) {
        ReleaseScope scope = {pid, config->cookie, RegisterWindowMessageW(GUARD_RELEASE)};
        EnumWindows(release_pending, (LPARAM)&scope);
        config->enabled = 0;
        UnmapViewOfFile(config);
    }
    if (mapping) CloseHandle(mapping);
    stop(hooks);
    CloseHandle(target); CloseHandle(ready); CloseHandle(stopped); CloseHandle(parent);
    FreeLibrary(library);
    return 0;
}
