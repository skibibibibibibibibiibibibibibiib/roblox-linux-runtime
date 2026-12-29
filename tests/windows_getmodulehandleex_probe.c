typedef unsigned long DWORD;
typedef void *HMODULE;
typedef const unsigned short *LPCWSTR;
typedef int BOOL;

__declspec(dllimport) BOOL __stdcall GetModuleHandleExW(
    DWORD flags, LPCWSTR name, HMODULE *module);
__declspec(dllimport) HMODULE __stdcall GetModuleHandleW(LPCWSTR name);
__declspec(dllimport) BOOL __stdcall FreeLibrary(HMODULE module);
__declspec(dllimport) DWORD __stdcall GetLastError(void);
__declspec(dllimport) void __stdcall SetLastError(DWORD error);
__declspec(dllimport) void __stdcall ExitProcess(DWORD code);

#define GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT 0x00000002UL
#define GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS 0x00000004UL
#define ERROR_MOD_NOT_FOUND 126UL
#define PROBE_SUCCESS 0x61UL

static const unsigned short kernel32_name[] = {
    'k','e','r','n','e','l','3','2','.','d','l','l',0
};
static const unsigned short missing_name[] = {
    'c','r','-','g','e','t','m','o','d','u','l','e','-','m','i','s','s','i','n','g',
    '.','d','l','l',0
};

void entry(void)
{
    HMODULE expected, actual = 0;
    DWORD error;

    expected = GetModuleHandleW(kernel32_name);
    if (!expected) ExitProcess(0xe1);

    if (!GetModuleHandleExW(0, kernel32_name, &actual)) ExitProcess(0xe2);
    if (actual != expected) ExitProcess(0xe3);
    if (!FreeLibrary(actual)) ExitProcess(0xe4);

    actual = 0;
    if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                            kernel32_name, &actual)) ExitProcess(0xe5);
    if (actual != expected) ExitProcess(0xe6);

    actual = 0;
    if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                            0, &actual)) ExitProcess(0xe7);
    if (!actual) ExitProcess(0xe8);
    expected = actual;

    actual = 0;
    if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS |
                                GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                            (LPCWSTR)entry, &actual)) ExitProcess(0xe9);
    if (!actual || actual != expected) ExitProcess(0xea);

    actual = (HMODULE)1;
    SetLastError(0x5c21);
    if (GetModuleHandleExW(0, missing_name, &actual)) ExitProcess(0xeb);
    error = GetLastError();
    if (actual || error != ERROR_MOD_NOT_FOUND) ExitProcess(0xec);

    ExitProcess(PROBE_SUCCESS);
}
