#pragma once
#include <windows.h>
#include <stdint.h>
#include <wchar.h>

static BOOL guard_mapping_name(wchar_t *name,size_t count,HANDLE process,DWORD pid) {
    FILETIME creation,exit_time,kernel,user;
    if (!GetProcessTimes(process,&creation,&exit_time,&kernel,&user)) return FALSE;
    uint64_t token=((uint64_t)creation.dwHighDateTime<<32)|creation.dwLowDateTime;
    int length=_snwprintf(name,count,L"Local\\AgentDesktops.LaunchGuard.%lu.%llu",pid,(unsigned long long)token);
    return length>=0 && (size_t)length<count;
}

#define GUARD_MAGIC 0x41444732u
#define PROP_COOKIE L"AgentDesktops.Guard.Cookie"
#define PROP_ASSIGNED L"AgentDesktops.Guard.Assigned"
#define PROP_OLD_CLOAK L"AgentDesktops.Guard.OldCloak"
#define PROP_BEFORE_SHOW L"AgentDesktops.Guard.BeforeShow"
#define GUARD_RELEASE L"AgentDesktops.Guard.Release"
#define GUARD_PREPARE L"AgentDesktops.Guard.PrepareView"
#define PROP_ALPHA_MODE L"AgentDesktops.Guard.AlphaMode"
#define PROP_OLD_STYLE L"AgentDesktops.Guard.OldStyle"
#define PROP_OLD_ALPHA L"AgentDesktops.Guard.OldAlpha"
#define PROP_OLD_FLAGS L"AgentDesktops.Guard.OldAlphaFlags"
#define PROP_OLD_COLOR L"AgentDesktops.Guard.OldColor"
#define PROP_ORIGINAL_STYLE L"AgentDesktops.Guard.OriginalStyle"
#define GUARD_MANUAL L"AgentDesktops.Guard.Manual"
#define GUARD_DETACH L"AgentDesktops.Guard.Detach"
#define GUARD_ADOPT L"AgentDesktops.Guard.Adopt"

#pragma pack(push, 1)
typedef struct {
    uint32_t magic;
    uint32_t pid;
    uint64_t creation;
    uint32_t cookie;
    uint32_t enabled;
    uint32_t manual;
    uint32_t owner_pid;
    uint64_t owner_creation;
    uint32_t host_pid;
    uint32_t reserved;
    uint64_t host_creation;
} GuardConfig;
#pragma pack(pop)
