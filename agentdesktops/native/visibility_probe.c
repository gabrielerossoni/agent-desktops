#include "launch_guard.h"
#include <stdio.h>

static wchar_t *report_path;
static DWORD foreground_acquired;
static HBRUSH brush;
static wchar_t *child_executable, *child_report;
static unsigned ticks;
static HWND visible_window;
static DWORD detached_api_checks;
static BOOL manual_child;
static DWORD child_attempts, child_successes;
static PROCESS_INFORMATION held_child;
static BOOL replacing;

static BOOL spawn_child(DWORD flags) {
    if (!child_executable || held_child.hProcess) return FALSE;
    wchar_t command[4096];
    _snwprintf(command,4096,L"\"%ls\" \"%ls\"",child_executable,child_report);
    STARTUPINFOW startup={sizeof(startup)};PROCESS_INFORMATION process={0};
    child_attempts++;
    if (!CreateProcessW(child_executable,command,NULL,NULL,FALSE,flags,NULL,NULL,&startup,&process)) return FALSE;
    child_successes++;
    if (flags & CREATE_SUSPENDED) held_child=process;
    else { CloseHandle(process.hThread);CloseHandle(process.hProcess); }
    return TRUE;
}

static void report(void) {
    FILE *stream = _wfopen(report_path, L"wb");
    if (stream) {
        fprintf(stream, "{\"foreground_acquired_before_assignment\":%lu,\"suppressed_sounds\":%llu,\"detached_api_checks\":%lu,\"child_attempts\":%lu,\"child_successes\":%lu,\"held_child_pid\":%lu}", foreground_acquired,
            (unsigned long long)(UINT_PTR)GetPropW(visible_window, L"AgentDesktops.Guard.SuppressedSounds"), detached_api_checks,
            child_attempts,child_successes,held_child.dwProcessId);
        fclose(stream);
    }
}

static LRESULT CALLBACK procedure(HWND hwnd, UINT message, WPARAM wparam, LPARAM lparam) {
    if (message == WM_APP + 40) {
        replacing=TRUE;DestroyWindow(hwnd);replacing=FALSE;
        visible_window=CreateWindowExW(WS_EX_APPWINDOW,L"AgentDesktops.VisibilityProbe",L"",
            WS_OVERLAPPEDWINDOW|WS_VISIBLE,100,100,500,350,NULL,NULL,GetModuleHandleW(NULL),NULL);
        SetTimer(visible_window,1,50,NULL);report();return (LRESULT)visible_window;
    }
    if (message == WM_APP + 37) {
        /* Invalid NULL never activates a window, but exercises the released API. */
        SetForegroundWindow(NULL); detached_api_checks++; report(); return 1;
    }
    if (message == WM_APP + 38) { BOOL success=spawn_child((DWORD)wparam);report();return success; }
    if (message == WM_APP + 39) {
        if (!held_child.hThread) return -1;
        DWORD previous=ResumeThread(held_child.hThread);report();return previous;
    }
    if (message == WM_PAINT) {
        PAINTSTRUCT paint;
        HDC dc = BeginPaint(hwnd, &paint);
        FillRect(dc, &paint.rcPaint, brush);
        EndPaint(hwnd, &paint);
        return 0;
    }
    if (message == WM_TIMER) {
        if (++ticks == 10 && child_executable && !manual_child) spawn_child(0);
        report(); return 0;
    }
    if (message == WM_DESTROY) { report(); if (!replacing) PostQuitMessage(0); return 0; }
    return DefWindowProcW(hwnd, message, wparam, lparam);
}

int wmain(int argc, wchar_t **argv) {
    if (argc < 2 || argc > 5) return 2;
    report_path = argv[1];
    if (argc >= 4) { child_executable = argv[2]; child_report = argv[3]; }
    if (argc == 5 && !wcscmp(argv[4],L"--manual-child")) manual_child=TRUE;
    typedef BOOL (WINAPI *SetDpiContext)(HANDLE);
    SetDpiContext set_dpi = (SetDpiContext)GetProcAddress(GetModuleHandleW(L"user32.dll"), "SetProcessDpiAwarenessContext");
    if (set_dpi) set_dpi(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
    brush = CreateSolidBrush(RGB(19, 209, 71));
    HINSTANCE instance = GetModuleHandleW(NULL);
    WNDCLASSW cls = {0};
    cls.lpfnWndProc = procedure; cls.hInstance = instance;
    cls.lpszClassName = L"AgentDesktops.VisibilityProbe"; cls.hbrBackground = brush;
    RegisterClassW(&cls);
    CreateWindowExW(0, cls.lpszClassName, L"AgentDesktops hidden helper", WS_OVERLAPPEDWINDOW,
        100, 100, 500, 350, NULL, NULL, instance, NULL);
    HWND hwnd = CreateWindowExW(WS_EX_APPWINDOW, cls.lpszClassName, L"AgentDesktops visibility probe",
        WS_OVERLAPPEDWINDOW | WS_VISIBLE, 100, 100, 500, 350, NULL, NULL, instance, NULL);
    visible_window = hwnd;
    if (argc == 3 && !wcscmp(argv[2], L"--audio-test")) {
        /* Never call the real sound APIs unless the guard confirms both hooks. */
        if ((UINT_PTR)GetPropW(hwnd, L"AgentDesktops.Guard.ProtectionHooks") != 7) return 6;
        MessageBeep(MB_OK); Beep(440, 100);
        SendMessageW(hwnd, WM_NULL, 0, 0);
    }
    ShowWindow(hwnd, SW_SHOW);
    ShowWindow(hwnd, SW_SHOW);
    SetWindowPos(hwnd, HWND_TOP, 100, 100, 500, 350, SWP_SHOWWINDOW);
    SetForegroundWindow(hwnd);
    if (GetForegroundWindow() == hwnd && !GetPropW(hwnd, PROP_ASSIGNED)) foreground_acquired++;
    UpdateWindow(hwnd);
    SetTimer(hwnd, 1, 50, NULL);
    report();
    MSG message;
    while (GetMessageW(&message, NULL, 0, 0) > 0) {
        TranslateMessage(&message); DispatchMessageW(&message);
    }
    DeleteObject(brush);
    if (held_child.hThread) CloseHandle(held_child.hThread);
    if (held_child.hProcess) CloseHandle(held_child.hProcess);
    return 0;
}
