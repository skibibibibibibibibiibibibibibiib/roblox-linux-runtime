/* Ordinary minimal PE startup probe. The sentinel proves entry-point execution. */
typedef unsigned long DWORD;
typedef void *HMODULE;
__declspec(dllimport) HMODULE __stdcall GetModuleHandleW(const unsigned short *name);
__declspec(dllimport) void __stdcall ExitProcess(DWORD code);
int _fltused = 0;

void entry(void) {
    ExitProcess(GetModuleHandleW(0) ? 0x51a7UL : 0xe001UL);
}
