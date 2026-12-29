/* Wine-only diagnostic. Do not run this PE directly on a Windows desktop.
 *
 * Raises STATUS_SERVICE_NOTIFICATION hard errors, the native request behind a
 * system-displayed message box, with ordinary, empty and unreadable strings. */
typedef unsigned long DWORD;
typedef unsigned short WCHAR;
typedef long NTSTATUS;
typedef void *PVOID;
typedef struct { unsigned short Length, MaximumLength; const WCHAR *Buffer; } UNICODE_STRING;

__declspec(dllimport) NTSTATUS __stdcall NtRaiseHardError(
    NTSTATUS status, DWORD count, DWORD parameter_mask, PVOID *parameters,
    DWORD response_option, DWORD *response);
__declspec(dllimport) void __stdcall ExitProcess(DWORD code);
int _fltused = 0;

static const WCHAR caption[] = L"cr-probe caption";
static const WCHAR text[] = L"first line \x00e9\r\nsecond\tline";

static NTSTATUS notify(NTSTATUS status, UNICODE_STRING *message, UNICODE_STRING *title) {
    PVOID parameters[4];
    DWORD response = 0;
    parameters[0] = message;
    parameters[1] = title;
    parameters[2] = 0;
    parameters[3] = 0;
    return NtRaiseHardError(status, 4, 3, parameters, 0, &response);
}

void entry(void) {
    const NTSTATUS not_implemented = (NTSTATUS)0xC0000002UL;
    UNICODE_STRING title = { sizeof(caption) - 2, sizeof(caption), caption };
    UNICODE_STRING message = { sizeof(text) - 2, sizeof(text), text };
    UNICODE_STRING unreadable = { 32, 32, (const WCHAR *)16 };

    if (notify(0x50000018L, &message, &title) != not_implemented) ExitProcess(0x21);
    if (notify(0x40000018L, &unreadable, 0) != not_implemented) ExitProcess(0x22);
    /* An unrelated hard error must not have its parameters read as strings. */
    if (notify((NTSTATUS)0xC0000005UL, &message, &title) != not_implemented) ExitProcess(0x23);
    ExitProcess(0x41);
}
