#include <windows.h>
#include <stdint.h>
#include <wchar.h>
#include "detours.h"
#include "launch_guard.h"

#define GATE_MAGIC 0x41445031u
#define SLOTS 32

#pragma pack(push, 4)
struct Ticket {
    volatile LONG state; DWORD pid; DWORD tid; DWORD reserved;
    uint64_t creation; DWORD result; DWORD unused;
};
struct Gate { DWORD magic; DWORD version; DWORD bytes; volatile LONG ready; Ticket tickets[SLOTS]; };
#pragma pack(pop)

typedef LONG (NTAPI *CreateProcessNative)(PHANDLE, PHANDLE, ULONG, ULONG, PVOID, PVOID, ULONG, ULONG, PVOID, PVOID, PVOID);
typedef LONG (NTAPI *ResumeNative)(HANDLE, PULONG);
static CreateProcessNative original_create;
static ResumeNative native_resume;
static const volatile GuardConfig *config;
static Gate *gate;

static uint64_t creation(HANDLE process) {
    FILETIME start, end, kernel, user;
    if (!GetProcessTimes(process, &start, &end, &kernel, &user)) return 0;
    return ((uint64_t)start.dwHighDateTime << 32) | start.dwLowDateTime;
}

static BOOL owner_alive(void) {
    DWORD pid = config->owner_pid;
    uint64_t token = config->owner_creation;
    HANDLE owner = OpenProcess(SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION, FALSE, pid);
    if (!owner) return FALSE;
    BOOL alive = creation(owner) == token && WaitForSingleObject(owner, 0) == WAIT_TIMEOUT;
    CloseHandle(owner);
    return alive;
}

static LONG NTAPI guarded_create(PHANDLE process, PHANDLE thread, ULONG process_access, ULONG thread_access,
        PVOID process_attributes, PVOID thread_attributes, ULONG process_flags, ULONG thread_flags,
        PVOID parameters, PVOID create_info, PVOID attributes) {
    if (!config || !config->enabled)
        return original_create(process, thread, process_access, thread_access, process_attributes, thread_attributes,
                               process_flags, thread_flags, parameters, create_info, attributes);
    if (!owner_alive()) return (LONG)0xC0000022;  // STATUS_ACCESS_DENIED, no child exists.
    LONG status = original_create(process, thread, process_access, thread_access, process_attributes, thread_attributes,
                                 process_flags, thread_flags | 1, parameters, create_info, attributes);
    if (status < 0) return status;
    LONG created_status = status;
    Ticket *ticket = NULL;
    for (unsigned i = 0; i < SLOTS; i++)
        if (InterlockedCompareExchange(&gate->tickets[i].state, 4, 0) == 0) { ticket = &gate->tickets[i]; break; }
    if (ticket) {
        ticket->pid = GetProcessId(*process); ticket->tid = GetThreadId(*thread);
        ticket->creation = creation(*process); ticket->result = 0;
        InterlockedExchange(&ticket->state, 1);
        ULONGLONG deadline = GetTickCount64() + 15000;
        while (ticket->state == 1 && owner_alive() && GetTickCount64() < deadline) Sleep(5);
        BOOL prepared = ticket->state == 2 && owner_alive();
        if (prepared) {
            InterlockedExchange(&ticket->state, 0);
            if (!(thread_flags & 1)) {
                status = native_resume(*thread, NULL);
                if (status < 0) goto Deny;
            }
            return created_status;
        }
        /* Never recycle a cancelled slot: a delayed guardian may still be
           acknowledging this exact generation. Its stale write cannot then
           authorize an unrelated child. Restart after repeated gate failures. */
        InterlockedExchange(&ticket->state, 5);
    }
Deny:
    /* This initial thread has never run. Preserve the mother app/documents. */
    TerminateProcess(*process, 1);
    CloseHandle(*thread); CloseHandle(*process);
    *process = NULL; *thread = NULL;
    return (LONG)0xC0000022;
}

extern "C" __declspec(dllexport) void AgentDesktopsProcessGate(void) {}

extern "C" BOOL WINAPI DllMain(HINSTANCE module, DWORD reason, LPVOID reserved) {
    (void)reserved;
    if (reason != DLL_PROCESS_ATTACH) return TRUE;
    DisableThreadLibraryCalls(module);
    wchar_t name[160];
    if (!guard_mapping_name(name,160,GetCurrentProcess(),GetCurrentProcessId())) return FALSE;
    HANDLE mapping = OpenFileMappingW(FILE_MAP_READ, FALSE, name);
    if (!mapping) return FALSE;  // Never start an unprepared target.
    config = (const volatile GuardConfig *)MapViewOfFile(mapping, FILE_MAP_READ, 0, 0, sizeof(GuardConfig));
    if (!config || config->magic != GUARD_MAGIC || config->pid != GetCurrentProcessId()
            || config->creation != creation(GetCurrentProcess()) || !config->enabled || !owner_alive()) return FALSE;
    if (!DetourRestoreAfterWith()) return FALSE;
    HMODULE pinned = NULL;
    if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_PIN | GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS,
            (LPCWSTR)(ULONG_PTR)&DllMain, &pinned)) return FALSE;
    _snwprintf(name, 160, L"Local\\AgentDesktops.ProcessGate.%lu.%llu", GetCurrentProcessId(), (unsigned long long)config->creation);
    HANDLE gate_mapping = CreateFileMappingW(INVALID_HANDLE_VALUE, NULL, PAGE_READWRITE, 0, sizeof(Gate), name);
    if (!gate_mapping || GetLastError() == ERROR_ALREADY_EXISTS) return FALSE;
    gate = (Gate *)MapViewOfFile(gate_mapping, FILE_MAP_READ | FILE_MAP_WRITE, 0, 0, sizeof(Gate));
    if (!gate) return FALSE;
    ZeroMemory(gate, sizeof(Gate)); gate->magic = GATE_MAGIC; gate->version = 1; gate->bytes = sizeof(Gate);
    HMODULE ntdll = GetModuleHandleW(L"ntdll.dll");
    original_create = (CreateProcessNative)GetProcAddress(ntdll, "NtCreateUserProcess");
    native_resume = (ResumeNative)GetProcAddress(ntdll, "NtResumeThread");
    if (!original_create || !native_resume) return FALSE;
    if (DetourTransactionBegin() != NO_ERROR) return FALSE;
    if (DetourUpdateThread(GetCurrentThread()) != NO_ERROR
            || DetourAttach(&(PVOID&)original_create, (PVOID)guarded_create) != NO_ERROR) {
        DetourTransactionAbort(); return FALSE;
    }
    if (DetourTransactionCommit() != NO_ERROR) return FALSE;
    InterlockedExchange(&gate->ready, 1);
    return TRUE;
}
