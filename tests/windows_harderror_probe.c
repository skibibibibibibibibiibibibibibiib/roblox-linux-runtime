/* Wine-only diagnostic. Do not run this PE directly on a Windows desktop. */
typedef unsigned long DWORD;
typedef long NTSTATUS;
typedef void *HANDLE;
typedef void *PVOID;

__declspec(dllimport) HANDLE __stdcall GetStdHandle(DWORD handle);
__declspec(dllimport) int __stdcall WriteFile(HANDLE handle, const void *buffer,
                                               DWORD bytes, DWORD *written,
                                               void *overlapped);
__declspec(dllimport) NTSTATUS __stdcall NtRaiseHardError(
    NTSTATUS status, DWORD count, DWORD parameter_mask, PVOID *parameters,
    DWORD response_option, DWORD *response);
__declspec(dllimport) void __stdcall ExitProcess(DWORD code);
int _fltused = 0;

void entry(void) {
    PVOID parameters[4];
    parameters[0] = 0;
    parameters[1] = 0;
    parameters[2] = 0;
    parameters[3] = 0;
    DWORD response = 0;
    NTSTATUS status = NtRaiseHardError((NTSTATUS)0x50000018UL, 4, 3,
                                       parameters, 0, &response);
    char output[] = "NtRaiseHardError=0x00000000\n";
    DWORD value = (DWORD)status;
    for (DWORD i = 0; i < 8; ++i) {
        DWORD shift = 28 - (i * 4);
        DWORD digit = (value >> shift) & 15;
        output[19 + i] = digit < 10 ? '0' + digit : 'a' + digit - 10;
    }
    HANDLE stdout_handle = GetStdHandle((DWORD)-11);
    DWORD written = 0;
    if (!stdout_handle || !WriteFile(stdout_handle, output, sizeof(output) - 1,
                                     &written, 0) || written != sizeof(output) - 1)
        ExitProcess(1);
    ExitProcess(0);
}
