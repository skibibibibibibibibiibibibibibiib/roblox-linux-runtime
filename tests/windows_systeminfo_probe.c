/*
 * Read-only Wine diagnostic for NtQuerySystemInformation class 0x4d.
 * Reports only NTSTATUS and returned length; it does not inspect module data.
 */
typedef unsigned long DWORD;
typedef long NTSTATUS;
typedef void *HANDLE;

__declspec(dllimport) HANDLE __stdcall GetStdHandle(DWORD handle);
__declspec(dllimport) int __stdcall WriteFile(HANDLE handle, const void *buffer,
                                               DWORD bytes, DWORD *written,
                                               void *overlapped);
__declspec(dllimport) NTSTATUS __stdcall NtQuerySystemInformation(
    DWORD information_class, void *information, DWORD information_length,
    DWORD *return_length);
__declspec(dllimport) void __stdcall ExitProcess(DWORD code);
int _fltused = 0;
static unsigned char query_buffer[4096];
static char output[] =
    "NtQuerySystemInformation status=0x00000000 length=0x00000000\n";

static char *find_text(char *text, const char *needle) {
    for (char *at = text; *at; ++at) {
        char *left = at;
        const char *right = needle;
        while (*right && *left == *right) {
            ++left;
            ++right;
        }
        if (!*right)
            return at;
    }
    return 0;
}

static void write_hex8(char *out, DWORD value) {
    for (DWORD i = 0; i < 8; ++i) {
        DWORD digit = (value >> (28 - i * 4)) & 15;
        out[i] = digit < 10 ? '0' + digit : 'a' + digit - 10;
    }
}

void entry(void) {
    DWORD returned = 0;
    NTSTATUS status = NtQuerySystemInformation(0x4d, query_buffer,
                                               sizeof(query_buffer),
                                               &returned);
    char *status_digits = find_text(output, "status=0x") + 9;
    char *length_digits = find_text(output, "length=0x") + 9;
    write_hex8(status_digits, (DWORD)status);
    write_hex8(length_digits, returned);

    HANDLE stdout_handle = GetStdHandle((DWORD)-11);
    DWORD written = 0;
    if (!stdout_handle || !WriteFile(stdout_handle, output, sizeof(output) - 1,
                                     &written, 0) || written != sizeof(output) - 1)
        ExitProcess(1);
    ExitProcess(0);
}
