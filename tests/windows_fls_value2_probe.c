typedef unsigned long DWORD;
typedef void *PVOID;
typedef void *HMODULE;
typedef PVOID (__stdcall *FLS_GET_VALUE2)(DWORD);

__declspec(dllimport) HMODULE __stdcall GetModuleHandleW(const unsigned short *name);
__declspec(dllimport) void *__stdcall GetProcAddress(HMODULE module, const char *name);
__declspec(dllimport) DWORD __stdcall FlsAlloc(void *callback);
__declspec(dllimport) int __stdcall FlsSetValue(DWORD index, PVOID value);
__declspec(dllimport) int __stdcall FlsFree(DWORD index);
__declspec(dllimport) DWORD __stdcall GetLastError(void);
__declspec(dllimport) void __stdcall SetLastError(DWORD error);
__declspec(dllimport) void __stdcall ExitProcess(DWORD code);

static FLS_GET_VALUE2 resolve(HMODULE module)
{
    return (FLS_GET_VALUE2)GetProcAddress(module, "FlsGetValue2");
}

static void check_value(FLS_GET_VALUE2 fn, DWORD index, PVOID expected,
                        DWORD error, DWORD failure)
{
    PVOID value;

    SetLastError(error);
    value = fn(index);
    if (value != expected) ExitProcess(failure);
    if (GetLastError() != error) ExitProcess(failure + 0x10);
}

void entry(void)
{
    static const unsigned short kernelbase_name[] = {
        'k','e','r','n','e','l','b','a','s','e','.','d','l','l',0
    };
    static const unsigned short kernel32_name[] = {
        'k','e','r','n','e','l','3','2','.','d','l','l',0
    };
    HMODULE kernelbase = GetModuleHandleW(kernelbase_name);
    HMODULE kernel32 = GetModuleHandleW(kernel32_name);
    FLS_GET_VALUE2 from_kernelbase = resolve(kernelbase);
    FLS_GET_VALUE2 from_kernel32 = resolve(kernel32);
    DWORD index;
    PVOID marker = (PVOID)0x1234;

    if (!from_kernelbase || !from_kernel32) ExitProcess(0x21);
    index = FlsAlloc(0);
    if (index == 0xffffffffUL) ExitProcess(0x22);

    check_value(from_kernelbase, index, 0, 0x5c31, 0x23);
    check_value(from_kernel32, index, 0, 0x5c32, 0x25);

    if (!FlsSetValue(index, marker)) ExitProcess(0x27);
    check_value(from_kernelbase, index, marker, 0x5c33, 0x28);
    check_value(from_kernel32, index, marker, 0x5c34, 0x2a);

    if (!FlsFree(index)) ExitProcess(0x2c);
    ExitProcess(0x41);
}
