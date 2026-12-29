/* Ordinary parent/child startup signal control, unrelated to Roblox. */
typedef unsigned short WORD;
typedef unsigned long DWORD;
typedef int BOOL;
typedef void *HANDLE;
typedef unsigned short WCHAR;
typedef const WCHAR *LPCWSTR;
typedef WCHAR *LPWSTR;

typedef struct {
    DWORD cb;
    LPWSTR reserved;
    LPWSTR desktop;
    LPWSTR title;
    DWORD x, y, x_size, y_size, x_count_chars, y_count_chars, fill, flags;
    WORD show_window, reserved_count;
    unsigned char *reserved2;
    HANDLE std_input, std_output, std_error;
} STARTUPINFOW;

typedef struct {
    HANDLE hProcess;
    HANDLE hThread;
    DWORD process_id;
    DWORD thread_id;
} PROCESS_INFORMATION;

__declspec(dllimport) DWORD __stdcall GetEnvironmentVariableW(LPCWSTR name,
                                                               LPWSTR value,
                                                               DWORD size);
__declspec(dllimport) HANDLE __stdcall CreateEventW(void *attributes,
                                                     BOOL manual_reset,
                                                     BOOL initial_state,
                                                     LPCWSTR name);
__declspec(dllimport) HANDLE __stdcall OpenEventW(DWORD access, BOOL inherit,
                                                   LPCWSTR name);
__declspec(dllimport) BOOL __stdcall SetEvent(HANDLE event);
__declspec(dllimport) BOOL __stdcall CreateProcessW(
    LPCWSTR application, LPWSTR command_line, void *process_attributes,
    void *thread_attributes, BOOL inherit_handles, DWORD creation_flags,
    void *environment, LPCWSTR current_directory, STARTUPINFOW *startup,
    PROCESS_INFORMATION *process);
__declspec(dllimport) DWORD __stdcall WaitForSingleObject(HANDLE handle,
                                                          DWORD milliseconds);
__declspec(dllimport) BOOL __stdcall GetExitCodeProcess(HANDLE process,
                                                         DWORD *exit_code);
__declspec(dllimport) BOOL __stdcall CloseHandle(HANDLE handle);
__declspec(dllimport) void __stdcall ExitProcess(DWORD code);

#define NULL ((void *)0)
#define FALSE 0
#define TRUE 1
#define MAX_PATH 260
#define EVENT_MODIFY_STATE 0x0002UL
#define WAIT_OBJECT_0 0x00000000UL

static void clear_memory(void *memory, unsigned long size)
{
    volatile unsigned char *bytes = memory;
    while (size--) *bytes++ = 0;
}

#define PARENT_SUCCESS 0x53a1
#define CHILD_SUCCESS  0x53b2
#define EVENT_NAME L"CR.StartupHandshake.Control"

int _fltused = 0;

#ifdef STARTUP_HANDSHAKE_CHILD
void entry(void)
{
    HANDLE event = OpenEventW(EVENT_MODIFY_STATE, FALSE, EVENT_NAME);

    if (!event) ExitProcess(0x53e1);
    if (!SetEvent(event)) ExitProcess(0x53e2);
    if (!CloseHandle(event)) ExitProcess(0x53e3);
    ExitProcess(CHILD_SUCCESS);
}
#else
void entry(void)
{
    WCHAR child_path[MAX_PATH];
    STARTUPINFOW startup;
    PROCESS_INFORMATION process;
    DWORD path_length;
    HANDLE event;
    DWORD wait_result, child_status;

    clear_memory(&startup, sizeof(startup));
    clear_memory(&process, sizeof(process));
    path_length = GetEnvironmentVariableW(L"CR_STARTUP_HANDSHAKE_CHILD",
                                          child_path, MAX_PATH);
    if (!path_length || path_length >= MAX_PATH) ExitProcess(0x53e4);

    event = CreateEventW(NULL, TRUE, FALSE, EVENT_NAME);
    if (!event) ExitProcess(0x53e5);

    startup.cb = sizeof(startup);
    if (!CreateProcessW(child_path, NULL, NULL, NULL, FALSE, 0, NULL, NULL,
                        &startup, &process))
    {
        CloseHandle(event);
        ExitProcess(0x53e6);
    }

    wait_result = WaitForSingleObject(event, 5000);
    if (wait_result != WAIT_OBJECT_0)
    {
        WaitForSingleObject(process.hProcess, 5000);
        CloseHandle(process.hThread);
        CloseHandle(process.hProcess);
        CloseHandle(event);
        ExitProcess(0x53e7);
    }

    wait_result = WaitForSingleObject(process.hProcess, 5000);
    if (wait_result != WAIT_OBJECT_0 ||
        !GetExitCodeProcess(process.hProcess, &child_status) ||
        child_status != CHILD_SUCCESS)
    {
        CloseHandle(process.hThread);
        CloseHandle(process.hProcess);
        CloseHandle(event);
        ExitProcess(0x53e8);
    }

    CloseHandle(process.hThread);
    CloseHandle(process.hProcess);
    CloseHandle(event);
    ExitProcess(PARENT_SUCCESS);
}
#endif
