#define CR_WIN_IMPORT
#include "compat_win32.h"
__declspec(dllimport) void ExitProcess(uint32_t);
void entry(void) {
    CR_HANDLE event = CreateEventW(0, 0, 1, 0);
    if (!event) ExitProcess(1);
    if (WaitForSingleObject(event, 0) != CR_WAIT_OBJECT_0) ExitProcess(2);
    if (WaitForSingleObject(event, 0) != CR_WAIT_TIMEOUT) ExitProcess(3);
    if (!SetEvent(event) || !ResetEvent(event)) ExitProcess(4);
    if (!CloseHandle(event)) ExitProcess(5);
    if (SetEvent(event) || GetLastError() != 6) ExitProcess(6);
    ExitProcess(0);
}
