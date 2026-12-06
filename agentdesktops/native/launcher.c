#include <windows.h>
#include <wchar.h>
#include <stdio.h>
#include <string.h>

/* Console-free launcher. Installed versions are selected by one atomic JSON file. */
int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, PWSTR arguments, int show) {
    (void)instance; (void)previous; (void)show;
    wchar_t root[32768], runtime[32768], path[32768], command[32768];
    if (!GetModuleFileNameW(NULL, root, 32768)) return 2;
    wchar_t *slash = wcsrchr(root, L'\\'); if (!slash) return 2; *slash = 0;
    wcscpy(runtime, root);
    _snwprintf(path, 32768, L"%ls\\active.json", root);
    FILE *stream = _wfopen(path, L"rb");
    if (stream) {
        char buffer[4097] = {0}, version[129] = {0};
        size_t length = fread(buffer, 1, 4096, stream); fclose(stream);
        if (length == 4096) return 3;
        char *key = strstr(buffer, "\"version\"");
        if (!key || !(key = strchr(key, ':')) || !(key = strchr(key, '"'))) return 3;
        size_t i = 0; key++;
        while (*key && *key != '"' && i < 128) {
            char c = *key++;
            if (!((c >= '0' && c <= '9') || (c >= 'a' && c <= 'z') || c == '.' || c == '-')) return 3;
            version[i++] = c;
        }
        if (!i || *key != '"' || strstr(version, "..")) return 3;
        wchar_t wide_version[129]; MultiByteToWideChar(CP_UTF8, 0, version, -1, wide_version, 129);
        _snwprintf(runtime, 32768, L"%ls\\versions\\%ls", root, wide_version);
        _snwprintf(path, 32768, L"%ls\\state", root);
        SetEnvironmentVariableW(L"AGENTDESKTOPS_STATE_DIR", path);
    }
    _snwprintf(path, 32768, L"%ls\\python\\python.exe", runtime);
    int count = _snwprintf(command, 32768, L"\"%ls\" \"%ls\\agentdesktops-mcp.py\" %ls", path, runtime, arguments);
    if (count < 0 || count >= 32767) return 4;
    STARTUPINFOW startup = {sizeof(startup)};
    startup.dwFlags = STARTF_USESTDHANDLES;
    HANDLE originals[] = {GetStdHandle(STD_INPUT_HANDLE),GetStdHandle(STD_OUTPUT_HANDLE),GetStdHandle(STD_ERROR_HANDLE)};
    HANDLE duplicates[3] = {0};
    for (int i = 0; i < 3; i++) {
        if (!originals[i] || originals[i] == INVALID_HANDLE_VALUE || !DuplicateHandle(GetCurrentProcess(), originals[i],
                GetCurrentProcess(), &duplicates[i], 0, TRUE, DUPLICATE_SAME_ACCESS)) {
            SECURITY_ATTRIBUTES security = {sizeof(security),NULL,TRUE};
            duplicates[i] = CreateFileW(L"NUL", i ? GENERIC_WRITE : GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, &security, OPEN_EXISTING, 0, NULL);
        }
    }
    startup.hStdInput = duplicates[0]; startup.hStdOutput = duplicates[1]; startup.hStdError = duplicates[2];
    PROCESS_INFORMATION process = {0};
    BOOL started = CreateProcessW(path, command, NULL, NULL, TRUE, CREATE_NO_WINDOW, NULL, runtime, &startup, &process);
    for (int i = 0; i < 3; i++) CloseHandle(duplicates[i]);
    if (!started) return 5;
    CloseHandle(process.hThread); WaitForSingleObject(process.hProcess, INFINITE);
    DWORD code = 1; GetExitCodeProcess(process.hProcess, &code); CloseHandle(process.hProcess);
    return (int)code;
}
