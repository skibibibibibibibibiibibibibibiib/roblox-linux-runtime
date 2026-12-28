/* Ordinary PE probe for a dynamic FLS export lookup during DLL process attach. */
typedef unsigned long DWORD;
typedef void *PVOID;
typedef PVOID HMODULE;
typedef int BOOL;

__declspec(dllimport) HMODULE __stdcall GetModuleHandleW(const unsigned short *name);
__declspec(dllimport) PVOID __stdcall GetProcAddress(HMODULE module, const char *name);
__declspec(dllimport) HMODULE __stdcall LoadLibraryW(const unsigned short *name);
__declspec(dllimport) BOOL __stdcall FreeLibrary(HMODULE module);
__declspec(dllimport) void __stdcall ExitProcess(DWORD code);
int _fltused = 0;

static const unsigned short kernelbase_name[] = {
    'k','e','r','n','e','l','b','a','s','e','.','d','l','l',0
};
static const char fls_get_value2_name[] = "FlsGetValue2";
static const char observation_name[] = "GetFlsAttachObservation";
static const unsigned short attach_dll_name[] = {
    'w','i','n','d','o','w','s','-','f','l','s','-','a','t','t','a','c','h','-','p','r','o','b','e','.','d','l','l',0
};

#ifdef ATTACH_PROBE_EXE
typedef DWORD (__stdcall *GET_ATTACH_OBSERVATION)(void);

void entry(void) {
    HMODULE probe = LoadLibraryW(attach_dll_name);
    if (!probe) ExitProcess(0xe101UL);

    GET_ATTACH_OBSERVATION observe =
        (GET_ATTACH_OBSERVATION)GetProcAddress(probe, observation_name);
    if (!observe) ExitProcess(0xe102UL);

    DWORD observation = observe();
    if (!FreeLibrary(probe)) ExitProcess(0xe103UL);

    /* 0x51b7: DllMain completed after a missing lookup.
       0x51b8: DllMain completed and the export was present. */
    if (observation == 1) ExitProcess(0x51b7UL);
    if (observation == 2) ExitProcess(0x51b8UL);
    ExitProcess(0xe104UL);
}
#else
static DWORD fls_export_observation;

BOOL __stdcall DllMain(HMODULE instance, DWORD reason, PVOID reserved) {
    (void)instance;
    (void)reserved;
    if (reason == 1) {
        HMODULE kernelbase = GetModuleHandleW(kernelbase_name);
        if (!kernelbase) return 0;
        fls_export_observation =
            GetProcAddress(kernelbase, fls_get_value2_name) ? 2 : 1;
    }
    return 1;
}

__declspec(dllexport) DWORD __stdcall GetFlsAttachObservation(void) {
    return fls_export_observation;
}
#endif
