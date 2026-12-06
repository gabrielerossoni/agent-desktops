#include <windows.h>
#include <stdio.h>
#include <winternl.h>
#include "detours.h"

/* Prepare an already suspended process; never create a visible helper window. */
int wmain(int argc, wchar_t **argv) {
    if (argc != 3) return 2;
    DWORD pid = wcstoul(argv[1], NULL, 10);
    char library[32768]; BOOL substituted = FALSE;
    if (!WideCharToMultiByte(CP_ACP, WC_NO_BEST_FIT_CHARS, argv[2], -1, library, sizeof(library), NULL, &substituted)
            || substituted) return 3;
    HANDLE process = OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ | PROCESS_VM_WRITE | PROCESS_VM_OPERATION, FALSE, pid);
    if (!process) return 4;
    LPCSTR names[] = { library };
    BOOL result = DetourUpdateProcessWithDll(process, names, 1);
    DWORD error = GetLastError();
    if (!result) {
        PROCESS_BASIC_INFORMATION basic = {0};
        typedef LONG (NTAPI *Query)(HANDLE, ULONG, PVOID, ULONG, PULONG);
        Query query = (Query)GetProcAddress(GetModuleHandleW(L"ntdll.dll"), "NtQueryInformationProcess");
        PVOID image = NULL; WORD magic = 0; SIZE_T bytes = 0;
        LONG status = query ? query(process, 0, &basic, sizeof(basic), NULL) : -1;
        BOOL base_read = status >= 0 && ReadProcessMemory(process, (PBYTE)basic.PebBaseAddress + 2 * sizeof(PVOID), &image, sizeof(image), &bytes);
        BOOL header_read = base_read && ReadProcessMemory(process, image, &magic, sizeof(magic), &bytes);
        fprintf(stderr, "Preparation diagnostic: bits=%u MBI=%u query=%lx base_read=%d image=%p header_read=%d magic=%x\n",
                (unsigned)(sizeof(PVOID)*8), (unsigned)sizeof(MEMORY_BASIC_INFORMATION), status, base_read, image, header_read, magic);
    }
    CloseHandle(process);
    if (!result) { fprintf(stderr, "Import preparation failed: %lu\n", error); return 5; }
    return 0;
}
