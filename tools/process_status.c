/* Standard Win32 process launch and exit status reporting. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
int _fltused = 0;
static void line(const char *label, DWORD value) {
    char text[96];
    DWORD n = 0, written;
    while (*label && n < 80) text[n++] = *label++;
    text[n++] = '0'; text[n++] = 'x';
    for (int shift = 28; shift >= 0; shift -= 4) {
        unsigned digit = (value >> shift) & 15;
        text[n++] = digit < 10 ? '0' + digit : 'a' + digit - 10;
    }
    text[n++] = '\n';
    WriteFile(GetStdHandle(STD_OUTPUT_HANDLE), text, n, &written, 0);
}
void entry(void) {
    WCHAR path[2048], command[2080];
    DWORD n = GetEnvironmentVariableW(L"CR_PLAYER_EXE", path, 2048);
    if (!n || n >= 2048) { line("invalid_path=", ERROR_INVALID_PARAMETER); ExitProcess(2); }
    DWORD j = 0;
    command[j++] = '"';
    for (DWORD i = 0; i < n; ++i) command[j++] = path[i];
    command[j++] = '"';
    const WCHAR suffix[] = L" -app";
    for (DWORD i = 0; suffix[i]; ++i) command[j++] = suffix[i];
    command[j] = 0;
    STARTUPINFOW si = {0};
    PROCESS_INFORMATION pi = {0};
    si.cb = sizeof(si);
    if (!CreateProcessW(path, command, 0, 0, FALSE, 0, 0, 0, &si, &pi)) {
        line("create_process_error=", GetLastError()); ExitProcess(3);
    }
    line("created_pid=", pi.dwProcessId);
    DWORD wait = WaitForSingleObject(pi.hProcess, 90000);
    if (wait == WAIT_TIMEOUT) { line("wait_timeout=", wait); ExitProcess(4); }
    if (wait != WAIT_OBJECT_0) { line("wait_error=", GetLastError()); ExitProcess(5); }
    DWORD status = 0;
    if (!GetExitCodeProcess(pi.hProcess, &status)) { line("status_error=", GetLastError()); ExitProcess(6); }
    line("windows_exit_code=", status);
    CloseHandle(pi.hThread); CloseHandle(pi.hProcess);
    ExitProcess(0);
}
