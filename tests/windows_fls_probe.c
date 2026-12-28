/* Probe a newer KernelBase export and verify ordinary FLS calls independently. */
typedef unsigned long DWORD;
typedef void *PVOID;
typedef PVOID HMODULE;
typedef void (__stdcall *PFLS_CALLBACK_FUNCTION)(PVOID);
typedef PVOID (__stdcall *PFLS_GET_VALUE2)(DWORD index);

__declspec(dllimport) HMODULE __stdcall GetModuleHandleW(const unsigned short *name);
__declspec(dllimport) PVOID __stdcall GetProcAddress(HMODULE module, const char *name);
__declspec(dllimport) DWORD __stdcall FlsAlloc(PFLS_CALLBACK_FUNCTION callback);
__declspec(dllimport) int __stdcall FlsFree(DWORD index);
__declspec(dllimport) PVOID __stdcall FlsGetValue(DWORD index);
__declspec(dllimport) int __stdcall FlsSetValue(DWORD index, PVOID value);
__declspec(dllimport) void __stdcall SetLastError(DWORD error);
__declspec(dllimport) DWORD __stdcall GetLastError(void);
__declspec(dllimport) void __stdcall ExitProcess(DWORD code);
int _fltused = 0;

void entry(void) {
    static const unsigned short kernelbase_name[] = {
        'k','e','r','n','e','l','b','a','s','e','.','d','l','l',0
    };
    static const char export_name[] = "FlsGetValue2";
    static int value;
    HMODULE kernelbase = GetModuleHandleW(kernelbase_name);
    if (!kernelbase) ExitProcess(0xe001UL);

    PFLS_GET_VALUE2 get_value2 = (PFLS_GET_VALUE2)GetProcAddress(kernelbase, export_name);
    DWORD index = FlsAlloc(0);
    if (index == 0xffffffffUL) ExitProcess(0xe002UL);
    if (!FlsSetValue(index, &value)) ExitProcess(0xe003UL);
    if (FlsGetValue(index) != &value) ExitProcess(0xe004UL);
    int last_error_preserved = 0;
    if (get_value2) {
        SetLastError(0x1234UL);
        if (get_value2(index) != &value) ExitProcess(0xe006UL);
        last_error_preserved = GetLastError() == 0x1234UL;
    }
    if (!FlsFree(index)) ExitProcess(0xe005UL);

    /* 0x51a7: export absent, ordinary FLS operations passed.
       0x51a8: export present, value returned, last error preserved.
       0x51a9: export present, value returned, last error changed. */
    ExitProcess(!get_value2 ? 0x51a7UL :
                last_error_preserved ? 0x51a8UL : 0x51a9UL);
}
