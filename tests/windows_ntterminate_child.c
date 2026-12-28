/* Ordinary PE test for Wine's NtTerminateProcess status propagation. */
typedef unsigned long DWORD;
typedef long NTSTATUS;
typedef void *HANDLE;

__declspec(dllimport) HANDLE __stdcall GetCurrentProcess(void);
__declspec(dllimport) NTSTATUS __stdcall NtTerminateProcess(HANDLE process,
                                                            NTSTATUS status);
__declspec(dllimport) void __stdcall ExitProcess(DWORD code);

void entry(void) {
    NTSTATUS status = NtTerminateProcess(GetCurrentProcess(),
                                         (NTSTATUS)0xc00000bbUL);
    ExitProcess(status ? 7 : 8);
}
