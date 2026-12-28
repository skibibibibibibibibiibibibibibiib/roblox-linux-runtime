/* Probe a newer KernelBase export and verify ordinary FLS calls independently. */
typedef unsigned long DWORD;
typedef void *PVOID;
typedef PVOID HMODULE;
typedef void (__stdcall *PFLS_CALLBACK_FUNCTION)(PVOID);

__declspec(dllimport) HMODULE __stdcall GetModuleHandleW(const unsigned short *name);
__declspec(dllimport) PVOID __stdcall GetProcAddress(HMODULE module, const char *name);
__declspec(dllimport) DWORD __stdcall FlsAlloc(PFLS_CALLBACK_FUNCTION callback);
__declspec(dllimport) int __stdcall FlsFree(DWORD index);
__declspec(dllimport) PVOID __stdcall FlsGetValue(DWORD index);
__declspec(dllimport) int __stdcall FlsSetValue(DWORD index, PVOID value);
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

    int export_present = GetProcAddress(kernelbase, export_name) != 0;
    DWORD index = FlsAlloc(0);
    if (index == 0xffffffffUL) ExitProcess(0xe002UL);
    if (!FlsSetValue(index, &value)) ExitProcess(0xe003UL);
    if (FlsGetValue(index) != &value) ExitProcess(0xe004UL);
    if (!FlsFree(index)) ExitProcess(0xe005UL);

    /* 0x51a7 means export absent, ordinary FLS fallback worked.
       0x51a8 means export present, ordinary FLS also worked. */
    ExitProcess(export_present ? 0x51a8UL : 0x51a7UL);
}
