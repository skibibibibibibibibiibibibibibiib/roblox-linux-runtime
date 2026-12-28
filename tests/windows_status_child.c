/* Synthetic child for testing status reporting, not a reproduction of Player failure. */
__declspec(dllimport) void __stdcall ExitProcess(unsigned long code);

void entry(void) {
    ExitProcess(0xc00000bbUL);
}
