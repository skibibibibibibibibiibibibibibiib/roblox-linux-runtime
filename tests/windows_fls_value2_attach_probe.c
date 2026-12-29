typedef unsigned long DWORD;
typedef void *PVOID;
typedef void *HMODULE;
typedef int BOOL;
typedef PVOID (__stdcall *FLS_GET_VALUE2)(DWORD);
typedef DWORD (__stdcall *GET_ATTACH_RESULT)(void);

__declspec(dllimport) HMODULE __stdcall GetModuleHandleW(const unsigned short *name);
__declspec(dllimport) void *__stdcall GetProcAddress(HMODULE module, const char *name);
__declspec(dllimport) HMODULE __stdcall LoadLibraryW(const unsigned short *name);
__declspec(dllimport) BOOL __stdcall FreeLibrary(HMODULE module);
__declspec(dllimport) DWORD __stdcall FlsAlloc(void *callback);
__declspec(dllimport) BOOL __stdcall FlsSetValue(DWORD index, PVOID value);
__declspec(dllimport) BOOL __stdcall FlsFree(DWORD index);
__declspec(dllimport) DWORD __stdcall GetLastError(void);
__declspec(dllimport) void __stdcall SetLastError(DWORD error);
__declspec(dllimport) void __stdcall ExitProcess(DWORD code);

static const unsigned short kernelbase_name[] = {
    'k','e','r','n','e','l','b','a','s','e','.','d','l','l',0
};
static const unsigned short attach_dll_name[] = {
    'w','i','n','d','o','w','s','-','f','l','s','-','v','a','l','u','e','2','-',
    'a','t','t','a','c','h','.','d','l','l',0
};
static const char fls_get_value2_name[] = "FlsGetValue2";
static const char attach_result_name[] = "GetFlsValue2AttachResult";

#ifdef ATTACH_PROBE_EXE
void entry(void)
{
    HMODULE module = LoadLibraryW(attach_dll_name);
    GET_ATTACH_RESULT get_result;
    DWORD result;

    if (!module) ExitProcess(0x21);
    get_result = (GET_ATTACH_RESULT)GetProcAddress(module, attach_result_name);
    if (!get_result) ExitProcess(0x22);
    result = get_result();
    if (!FreeLibrary(module)) ExitProcess(0x23);
    ExitProcess(result);
}
#else
static DWORD attach_result = 0x20;

BOOL __stdcall DllMain(HMODULE instance, DWORD reason, PVOID reserved)
{
    HMODULE kernelbase;
    FLS_GET_VALUE2 get_value2;
    DWORD index;
    PVOID marker = (PVOID)0x1234;

    (void)instance;
    (void)reserved;
    if (reason != 1) return 1;

    kernelbase = GetModuleHandleW(kernelbase_name);
    if (!kernelbase) { attach_result = 0x24; return 1; }
    get_value2 = (FLS_GET_VALUE2)GetProcAddress(kernelbase, fls_get_value2_name);
    if (!get_value2) { attach_result = 0x25; return 1; }
    index = FlsAlloc(0);
    if (index == 0xffffffffUL) { attach_result = 0x26; return 1; }

    SetLastError(0x5c41);
    if (get_value2(index) != 0) attach_result = 0x27;
    else if (GetLastError() != 0x5c41) attach_result = 0x28;

    if (attach_result == 0x20 && !FlsSetValue(index, marker)) attach_result = 0x29;
    if (attach_result == 0x20) {
        SetLastError(0x5c42);
        if (get_value2(index) != marker) attach_result = 0x2a;
        else if (GetLastError() != 0x5c42) attach_result = 0x2b;
    }
    if (!FlsFree(index) && attach_result == 0x20) attach_result = 0x2c;
    if (attach_result == 0x20) attach_result = 0x41;
    return 1;
}

__declspec(dllexport) DWORD __stdcall GetFlsValue2AttachResult(void)
{
    return attach_result;
}
#endif
