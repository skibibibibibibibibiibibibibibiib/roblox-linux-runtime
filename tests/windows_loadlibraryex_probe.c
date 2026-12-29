typedef unsigned long DWORD;
typedef void *HANDLE;
typedef void *HMODULE;
typedef const unsigned short *LPCWSTR;
typedef int BOOL;

__declspec(dllimport) HMODULE __stdcall LoadLibraryExW(
    LPCWSTR name, HANDLE file, DWORD flags);
__declspec(dllimport) BOOL __stdcall FreeLibrary(HMODULE module);
__declspec(dllimport) DWORD __stdcall GetLastError(void);
__declspec(dllimport) void __stdcall SetLastError(DWORD error);
__declspec(dllimport) void __stdcall ExitProcess(DWORD code);

#define LOAD_LIBRARY_SEARCH_SYSTEM32 0x00000800UL
#define ERROR_MOD_NOT_FOUND 126UL
#define PROBE_SUCCESS 0x62UL

static const unsigned short kernel32_name[] = {
    'k','e','r','n','e','l','3','2','.','d','l','l',0
};
static const unsigned short missing_name[] = {
    'c','r','-','l','o','a','d','l','i','b','r','a','r','y','-','m','i','s','s','i','n','g',
    '.','d','l','l',0
};

void entry(void)
{
    HMODULE module;
    DWORD error;

    module = LoadLibraryExW(kernel32_name, 0, LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (!module) ExitProcess(0xe1);
    if (!FreeLibrary(module)) ExitProcess(0xe2);

    module = LoadLibraryExW(kernel32_name, 0, 0);
    if (!module) ExitProcess(0xe3);
    if (!FreeLibrary(module)) ExitProcess(0xe4);

    SetLastError(0x5c31);
    module = LoadLibraryExW(missing_name, 0, 0);
    if (module) ExitProcess(0xe5);
    error = GetLastError();
    if (error != ERROR_MOD_NOT_FOUND) ExitProcess(0xe6);

    ExitProcess(PROBE_SUCCESS);
}
