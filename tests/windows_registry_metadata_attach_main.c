typedef unsigned long DWORD;

__declspec(dllimport) DWORD __stdcall RegistryMetadataAttachProbe(void);
__declspec(dllimport) __declspec(noreturn) void __stdcall ExitProcess(unsigned int);

void entry(void) {
    ExitProcess(RegistryMetadataAttachProbe() == 0 ? 0x51b2u : 0x51b3u);
}
