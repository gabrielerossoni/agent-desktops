#include "launch_guard.h"
#include <dwmapi.h>
#include <wchar.h>
#include "MinHook.h"

static HMODULE module;
static HANDLE mapping;
static const volatile GuardConfig *config;
static UINT release_message;
static UINT prepare_message;
static UINT manual_message;
static UINT detach_message;
static UINT adopt_message;
static __thread HHOOK local_messages;
static __thread HHOOK local_cbt;
static __thread BOOL changing_cloak;
static INIT_ONCE activation_once = INIT_ONCE_STATIC_INIT;
static BOOL (WINAPI *original_foreground)(HWND);
static BOOL (WINAPI *original_message_beep)(UINT);
static BOOL (WINAPI *original_beep)(DWORD, DWORD);
static volatile LONG suppressed_sounds;
static DWORD protection_hooks;
static const volatile GuardConfig *current_config(void);

static BOOL WINAPI guarded_foreground(HWND hwnd) {
    const volatile GuardConfig *scope = current_config();
    if (scope) {
        DWORD cloak = 0;
        if (!scope->manual || (UINT_PTR)GetPropW(hwnd, PROP_ASSIGNED) != scope->cookie
                || FAILED(DwmGetWindowAttribute(hwnd, DWMWA_CLOAKED, &cloak, sizeof(cloak))) || cloak)
            return FALSE;
    }
    return original_foreground(hwnd);
}

static BOOL WINAPI guarded_message_beep(UINT type) {
    if (current_config()) { InterlockedIncrement(&suppressed_sounds); return TRUE; }
    return original_message_beep(type);
}

static BOOL WINAPI guarded_beep(DWORD frequency, DWORD duration) {
    if (current_config()) { InterlockedIncrement(&suppressed_sounds); return TRUE; }
    return original_beep(frequency, duration);
}

static BOOL CALLBACK protect_activation(PINIT_ONCE once, PVOID parameter, PVOID *context) {
    (void)once; (void)parameter; (void)context;
    /* Detours outlive Windows hook registrations. Keep their code/trampolines
       mapped until target exit; disabled scopes forward to original APIs. */
    HMODULE pinned = NULL;
    if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN,
            (LPCWSTR)(ULONG_PTR)&protect_activation, &pinned)) return TRUE;
    if (MH_Initialize() != MH_OK) return TRUE;
    if (MH_CreateHook((LPVOID)SetForegroundWindow, (LPVOID)guarded_foreground, (LPVOID *)&original_foreground) == MH_OK
            && MH_EnableHook((LPVOID)SetForegroundWindow) == MH_OK) protection_hooks |= 1;
    if (MH_CreateHook((LPVOID)MessageBeep, (LPVOID)guarded_message_beep, (LPVOID *)&original_message_beep) == MH_OK
            && MH_EnableHook((LPVOID)MessageBeep) == MH_OK) protection_hooks |= 2;
    if (MH_CreateHook((LPVOID)Beep, (LPVOID)guarded_beep, (LPVOID *)&original_beep) == MH_OK
            && MH_EnableHook((LPVOID)Beep) == MH_OK) protection_hooks |= 4;
    return TRUE;
}

typedef struct GuardThread {
    DWORD id;
    HHOOK messages;
    HHOOK cbt;
    struct GuardThread *next;
} GuardThread;

typedef struct {
    HWINEVENTHOOK events;
    DWORD pid;
    GuardThread *threads;
} GuardHooks;

static const volatile GuardConfig *current_config(void) {
    if (!config) {
        wchar_t name[160];
        if (!guard_mapping_name(name,160,GetCurrentProcess(),GetCurrentProcessId())) return NULL;
        mapping = OpenFileMappingW(FILE_MAP_READ, FALSE, name);
        if (!mapping) return NULL;
        config = (const volatile GuardConfig *)MapViewOfFile(mapping, FILE_MAP_READ, 0, 0, sizeof(GuardConfig));
        if (!config) return NULL;
    }
    FILETIME creation, exit_time, kernel, user;
    if (!GetProcessTimes(GetCurrentProcess(), &creation, &exit_time, &kernel, &user)) return NULL;
    uint64_t token = ((uint64_t)creation.dwHighDateTime << 32) | creation.dwLowDateTime;
    if (config->magic != GUARD_MAGIC || config->pid != GetCurrentProcessId()
            || config->creation != token || !config->enabled) return NULL;
    return config;
}

static BOOL application_window(HWND hwnd) {
    if (!IsWindow(hwnd) || (GetWindowLongPtrW(hwnd, GWL_STYLE) & WS_CHILD)
            || (GetWindowLongPtrW(hwnd, GWL_EXSTYLE) & WS_EX_TOOLWINDOW)) return FALSE;
    wchar_t name[128];
    GetClassNameW(hwnd, name, 128);
    return wcscmp(name, L"PROTOINPUTUI") && wcscmp(name, L"PROTORAWINPUT")
        && wcscmp(name, L"IME") && wcscmp(name, L"MSCTFIME UI");
}

static void protect(HWND hwnd) {
    const volatile GuardConfig *scope = current_config();
    if (!scope || !application_window(hwnd) || changing_cloak) return;
    InitOnceExecuteOnce(&activation_once, protect_activation, NULL, NULL);
    SetPropW(hwnd, L"AgentDesktops.Guard.ProtectionHooks", (HANDLE)(UINT_PTR)protection_hooks);
    DWORD pid = 0;
    GetWindowThreadProcessId(hwnd, &pid);
    LONG_PTR style = GetWindowLongPtrW(hwnd, GWL_STYLE);
    LONG_PTR extended = GetWindowLongPtrW(hwnd, GWL_EXSTYLE);
    if (pid != GetCurrentProcessId() || (style & WS_CHILD) || (extended & WS_EX_TOOLWINDOW)) return;
    if ((UINT_PTR)GetPropW(hwnd, PROP_ASSIGNED) == scope->cookie) return;
    if (!(UINT_PTR)GetPropW(hwnd, PROP_ORIGINAL_STYLE)) {
        SetPropW(hwnd, PROP_ORIGINAL_STYLE, (HANDLE)(UINT_PTR)(extended + 1));
        SetWindowLongPtrW(hwnd, GWL_EXSTYLE, extended | WS_EX_NOACTIVATE | WS_EX_APPWINDOW);
    }
    if ((UINT_PTR)GetPropW(hwnd, PROP_ALPHA_MODE) == scope->cookie) {
        SetLayeredWindowAttributes(hwnd, 0, 0, LWA_ALPHA);
        return;
    }
    if (!(UINT_PTR)GetPropW(hwnd, PROP_COOKIE)) {
        DWORD cloaked = 0;
        DwmGetWindowAttribute(hwnd, DWMWA_CLOAKED, &cloaked, sizeof(cloaked));
        SetPropW(hwnd, PROP_OLD_CLOAK, (HANDLE)(UINT_PTR)((cloaked & DWM_CLOAKED_APP) ? 2 : 1));
        SetPropW(hwnd, PROP_COOKIE, (HANDLE)(UINT_PTR)scope->cookie);
    }
    BOOL cloak = TRUE;
    changing_cloak = TRUE;
    HRESULT result = DwmSetWindowAttribute(hwnd, DWMWA_CLOAK, &cloak, sizeof(cloak));
    changing_cloak = FALSE;
    if (FAILED(result)) {
        RemovePropW(hwnd, PROP_COOKIE);
        RemovePropW(hwnd, PROP_OLD_CLOAK);
    }
}

__declspec(dllexport) LRESULT CALLBACK GuardMessages(int code, WPARAM wparam, LPARAM lparam) {
    if (code >= 0) {
        CWPSTRUCT *message = (CWPSTRUCT *)lparam;
        const volatile GuardConfig *scope = current_config();
        if (scope) {
            if (application_window(message->hwnd))
                SetPropW(message->hwnd, L"AgentDesktops.Guard.SuppressedSounds", (HANDLE)(UINT_PTR)suppressed_sounds);
            if (!release_message) release_message = RegisterWindowMessageW(GUARD_RELEASE);
            if (!prepare_message) prepare_message = RegisterWindowMessageW(GUARD_PREPARE);
            if (!manual_message) manual_message = RegisterWindowMessageW(GUARD_MANUAL);
            if (!detach_message) detach_message = RegisterWindowMessageW(GUARD_DETACH);
            if (!adopt_message) adopt_message = RegisterWindowMessageW(GUARD_ADOPT);
            BOOL owned = (UINT_PTR)GetPropW(message->hwnd, PROP_COOKIE) == scope->cookie
                || (UINT_PTR)GetPropW(message->hwnd, PROP_ASSIGNED) == scope->cookie;
            if (message->message == adopt_message && message->wParam == scope->cookie) {
                DWORD pid = 0;
                GetWindowThreadProcessId(message->hwnd, &pid);
                LONG_PTR style = GetWindowLongPtrW(message->hwnd, GWL_EXSTYLE);
                if (pid == GetCurrentProcessId() && application_window(message->hwnd)) {
                    if (!(UINT_PTR)GetPropW(message->hwnd, PROP_ORIGINAL_STYLE))
                        SetPropW(message->hwnd, PROP_ORIGINAL_STYLE, (HANDLE)(UINT_PTR)(style + 1));
                    LONG_PTR original = (LONG_PTR)(UINT_PTR)GetPropW(message->hwnd, PROP_ORIGINAL_STYLE) - 1;
                    SetPropW(message->hwnd, PROP_ASSIGNED, (HANDLE)(UINT_PTR)scope->cookie);
                    SetWindowLongPtrW(message->hwnd, GWL_EXSTYLE,
                        scope->manual ? original : original | WS_EX_NOACTIVATE | WS_EX_APPWINDOW);
                }
            } else if ((message->message == manual_message || message->message == detach_message)
                    && message->wParam == scope->cookie && owned) {
                LONG_PTR original = (LONG_PTR)(UINT_PTR)GetPropW(message->hwnd, PROP_ORIGINAL_STYLE) - 1;
                if (message->message == detach_message || scope->manual) {
                    SetWindowLongPtrW(message->hwnd, GWL_EXSTYLE, original);
                } else {
                    SetWindowLongPtrW(message->hwnd, GWL_EXSTYLE, original | WS_EX_NOACTIVATE | WS_EX_APPWINDOW);
                }
            } else if (message->message == prepare_message && message->wParam == scope->cookie
                    && (UINT_PTR)GetPropW(message->hwnd, PROP_COOKIE) == scope->cookie
                    && !(UINT_PTR)GetPropW(message->hwnd, PROP_ALPHA_MODE)) {
                HWND hwnd = message->hwnd;
                LONG_PTR style = GetWindowLongPtrW(hwnd, GWL_EXSTYLE);
                COLORREF color = 0;
                BYTE alpha = 255;
                DWORD flags = LWA_ALPHA;
                GetLayeredWindowAttributes(hwnd, &color, &alpha, &flags);
                SetPropW(hwnd, PROP_OLD_STYLE, (HANDLE)(UINT_PTR)(style + 1));
                SetPropW(hwnd, PROP_OLD_ALPHA, (HANDLE)(UINT_PTR)(alpha + 1));
                SetPropW(hwnd, PROP_OLD_FLAGS, (HANDLE)(UINT_PTR)(flags + 1));
                SetPropW(hwnd, PROP_OLD_COLOR, (HANDLE)(UINT_PTR)(color + 1));
                changing_cloak = TRUE;
                SetWindowLongPtrW(hwnd, GWL_EXSTYLE, style | WS_EX_LAYERED);
                if (SetLayeredWindowAttributes(hwnd, 0, 0, LWA_ALPHA)) {
                    SetPropW(hwnd, PROP_ALPHA_MODE, (HANDLE)(UINT_PTR)scope->cookie);
                    BOOL cloak = FALSE;
                    DwmSetWindowAttribute(hwnd, DWMWA_CLOAK, &cloak, sizeof(cloak));
                    DwmFlush();
                } else {
                    SetWindowLongPtrW(hwnd, GWL_EXSTYLE, style);
                }
                changing_cloak = FALSE;
            } else if (message->message == release_message && message->wParam == scope->cookie
                    && (UINT_PTR)GetPropW(message->hwnd, PROP_COOKIE) == scope->cookie) {
                BOOL cloak = FALSE;
                SetPropW(message->hwnd, PROP_ASSIGNED, (HANDLE)(UINT_PTR)scope->cookie);
                changing_cloak = TRUE;
                HRESULT result = DwmSetWindowAttribute(message->hwnd, DWMWA_CLOAK, &cloak, sizeof(cloak));
                changing_cloak = FALSE;
                if (SUCCEEDED(result)) {
                    if ((UINT_PTR)GetPropW(message->hwnd, PROP_ALPHA_MODE) == scope->cookie) {
                        LONG_PTR style = (LONG_PTR)(UINT_PTR)GetPropW(message->hwnd, PROP_OLD_STYLE) - 1;
                        BYTE alpha = (BYTE)((UINT_PTR)GetPropW(message->hwnd, PROP_OLD_ALPHA) - 1);
                        DWORD flags = (DWORD)((UINT_PTR)GetPropW(message->hwnd, PROP_OLD_FLAGS) - 1);
                        COLORREF color = (COLORREF)((UINT_PTR)GetPropW(message->hwnd, PROP_OLD_COLOR) - 1);
                        SetLayeredWindowAttributes(message->hwnd, color, alpha, flags);
                        SetWindowLongPtrW(message->hwnd, GWL_EXSTYLE, style);
                        RemovePropW(message->hwnd, PROP_ALPHA_MODE);
                        RemovePropW(message->hwnd, PROP_OLD_STYLE);
                        RemovePropW(message->hwnd, PROP_OLD_ALPHA);
                        RemovePropW(message->hwnd, PROP_OLD_FLAGS);
                        RemovePropW(message->hwnd, PROP_OLD_COLOR);
                    }
                    DwmFlush();
                    LONG_PTR original = (LONG_PTR)(UINT_PTR)GetPropW(message->hwnd, PROP_ORIGINAL_STYLE) - 1;
                    SetWindowLongPtrW(message->hwnd, GWL_EXSTYLE,
                        scope->manual ? original : original | WS_EX_NOACTIVATE | WS_EX_APPWINDOW);
                    RemovePropW(message->hwnd, PROP_COOKIE);
                    RemovePropW(message->hwnd, PROP_OLD_CLOAK);
                } else {
                    RemovePropW(message->hwnd, PROP_ASSIGNED);
                }
            } else if (message->message == WM_SHOWWINDOW || message->message == WM_WINDOWPOSCHANGING) {
                protect(message->hwnd);
                if (message->message == WM_SHOWWINDOW && message->wParam
                        && !(UINT_PTR)GetPropW(message->hwnd, PROP_BEFORE_SHOW)
                        && (UINT_PTR)GetPropW(message->hwnd, PROP_COOKIE) == scope->cookie) {
                    DWORD flags = 0;
                    DwmGetWindowAttribute(message->hwnd, DWMWA_CLOAKED, &flags, sizeof(flags));
                    if ((flags & DWM_CLOAKED_APP) || (UINT_PTR)GetPropW(message->hwnd, PROP_ALPHA_MODE) == scope->cookie)
                        SetPropW(message->hwnd, PROP_BEFORE_SHOW, (HANDLE)(UINT_PTR)scope->cookie);
                }
            }
        } else {
            if (local_messages) { UnhookWindowsHookEx(local_messages); local_messages = NULL; }
            if (local_cbt) { UnhookWindowsHookEx(local_cbt); local_cbt = NULL; }
        }
    }
    return CallNextHookEx(NULL, code, wparam, lparam);
}

__declspec(dllexport) LRESULT CALLBACK GuardCbt(int code, WPARAM wparam, LPARAM lparam) {
    if (code == HCBT_CREATEWND) protect((HWND)wparam);
    return CallNextHookEx(NULL, code, wparam, lparam);
}

static void CALLBACK on_event(HWINEVENTHOOK hook, DWORD event, HWND hwnd,
        LONG object, LONG child, DWORD thread, DWORD time) {
    (void)hook; (void)time;
    if (!current_config() || object != OBJID_WINDOW || child != CHILDID_SELF) return;
    if (event != EVENT_OBJECT_CREATE && event != EVENT_OBJECT_SHOW) return;
    if (!application_window(hwnd)) return;
    if (!local_messages) local_messages = SetWindowsHookExW(WH_CALLWNDPROC, GuardMessages, module, GetCurrentThreadId());
    if (!local_cbt) local_cbt = SetWindowsHookExW(WH_CBT, GuardCbt, module, GetCurrentThreadId());
    protect(hwnd);
}

static void add_thread(GuardHooks *hooks, DWORD id) {
    for (GuardThread *item = hooks->threads; item; item = item->next)
        if (item->id == id) return;
    GuardThread *item = (GuardThread *)HeapAlloc(GetProcessHeap(), HEAP_ZERO_MEMORY, sizeof(GuardThread));
    if (!item) return;
    item->id = id;
    item->messages = SetWindowsHookExW(WH_CALLWNDPROC, GuardMessages, module, id);
    item->cbt = SetWindowsHookExW(WH_CBT, GuardCbt, module, id);
    item->next = hooks->threads;
    hooks->threads = item;
}

static BOOL CALLBACK add_window_thread(HWND hwnd, LPARAM parameter) {
    GuardHooks *hooks = (GuardHooks *)parameter;
    DWORD pid = 0;
    DWORD thread = GetWindowThreadProcessId(hwnd, &pid);
    if (pid == hooks->pid && application_window(hwnd)) add_thread(hooks, thread);
    return TRUE;
}

__declspec(dllexport) void WINAPI GuardStop(HANDLE handle);

__declspec(dllexport) HANDLE WINAPI GuardStart(DWORD pid, DWORD thread) {
    GuardHooks *hooks = (GuardHooks *)HeapAlloc(GetProcessHeap(), HEAP_ZERO_MEMORY, sizeof(GuardHooks));
    if (!hooks) return NULL;
    hooks->events = SetWinEventHook(EVENT_OBJECT_CREATE, EVENT_OBJECT_SHOW, module, on_event,
                                    pid, 0, WINEVENT_INCONTEXT);
    hooks->pid = pid;
    add_thread(hooks, thread);
    EnumWindows(add_window_thread, (LPARAM)hooks);
    if (!hooks->events) {
        GuardStop(hooks);
        return NULL;
    }
    return hooks;
}

__declspec(dllexport) void WINAPI GuardStop(HANDLE handle) {
    GuardHooks *hooks = (GuardHooks *)handle;
    if (!hooks) return;
    if (hooks->events) UnhookWinEvent(hooks->events);
    for (GuardThread *item = hooks->threads; item;) {
        GuardThread *next = item->next;
        if (item->messages) UnhookWindowsHookEx(item->messages);
        if (item->cbt) UnhookWindowsHookEx(item->cbt);
        HeapFree(GetProcessHeap(), 0, item);
        item = next;
    }
    HeapFree(GetProcessHeap(), 0, hooks);
}

BOOL WINAPI DllMain(HINSTANCE instance, DWORD reason, LPVOID reserved) {
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) module = instance;
    if (reason == DLL_PROCESS_DETACH) {
        if (config) UnmapViewOfFile((LPCVOID)config);
        if (mapping) CloseHandle(mapping);
    }
    return TRUE;
}
