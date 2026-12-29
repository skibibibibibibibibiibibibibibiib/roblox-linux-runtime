/* Ordinary x64 PE for documented commit/decommit protection behavior. */
typedef unsigned short WORD;
typedef unsigned long DWORD;
typedef unsigned long long SIZE_T;
typedef void *PVOID;

typedef struct {
    PVOID BaseAddress;
    PVOID AllocationBase;
    DWORD AllocationProtect;
    WORD PartitionId;
    SIZE_T RegionSize;
    DWORD State;
    DWORD Protect;
    DWORD Type;
} MEMORY_BASIC_INFORMATION_X64;

#define MEM_COMMIT   0x1000UL
#define MEM_RESERVE  0x2000UL
#define MEM_DECOMMIT 0x4000UL
#define MEM_RELEASE  0x8000UL
#define MEM_RESERVE_STATE 0x2000UL
#define MEM_COMMIT_STATE  0x1000UL
#define PAGE_READWRITE 0x04UL
#define PAGE_READONLY  0x02UL

__declspec(dllimport) PVOID __stdcall VirtualAlloc(PVOID address, SIZE_T size,
                                                    DWORD type, DWORD protect);
__declspec(dllimport) int __stdcall VirtualProtect(PVOID address, SIZE_T size,
                                                   DWORD protect, DWORD *old_protect);
__declspec(dllimport) int __stdcall VirtualFree(PVOID address, SIZE_T size, DWORD type);
__declspec(dllimport) SIZE_T __stdcall VirtualQuery(const void *address,
                                                    MEMORY_BASIC_INFORMATION_X64 *info,
                                                    SIZE_T length);
__declspec(dllimport) void __stdcall ExitProcess(DWORD code);

int _fltused = 0;

void entry(void)
{
    MEMORY_BASIC_INFORMATION_X64 info;
    DWORD old_protect = 0;
    PVOID base = VirtualAlloc(0, 0x2000, MEM_RESERVE, PAGE_READWRITE);

    if (!base) ExitProcess(0x52e1);
    if (VirtualAlloc(base, 0x1000, MEM_COMMIT, PAGE_READWRITE) != base)
        ExitProcess(0x52e2);
    if (!VirtualProtect(base, 0x1000, PAGE_READONLY, &old_protect) ||
        old_protect != PAGE_READWRITE)
        ExitProcess(0x52e3);
    if (!VirtualFree(base, 0x1000, MEM_DECOMMIT)) ExitProcess(0x52e4);

    for (unsigned int i = 0; i < sizeof(info); ++i) ((unsigned char *)&info)[i] = 0;
    if (VirtualQuery(base, &info, sizeof(info)) != sizeof(info) ||
        info.State != MEM_RESERVE_STATE)
        ExitProcess(0x52e5);

    if (VirtualAlloc(base, 0x1000, MEM_COMMIT, PAGE_READWRITE) != base)
        ExitProcess(0x52e6);
    for (unsigned int i = 0; i < sizeof(info); ++i) ((unsigned char *)&info)[i] = 0;
    if (VirtualQuery(base, &info, sizeof(info)) != sizeof(info) ||
        info.State != MEM_COMMIT_STATE || info.Protect != PAGE_READWRITE)
        ExitProcess(0x52e8);

    if (!VirtualFree(base, 0, MEM_RELEASE)) ExitProcess(0x52e9);
    ExitProcess(0x52a1);
}
