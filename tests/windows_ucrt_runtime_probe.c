typedef unsigned long long size_t;
typedef unsigned long DWORD;

__declspec(dllimport) void *__cdecl malloc(size_t size);
__declspec(dllimport) void __cdecl free(void *ptr);
__declspec(dllimport) void *__cdecl memcpy(void *dst, const void *src, size_t size);
__declspec(dllimport) size_t __cdecl strlen(const char *text);
__declspec(dllimport) void __stdcall ExitProcess(DWORD code);

void entry(void)
{
    static const char expected[] = "wine-ucrt-import-smoke";
    char *copy = (char *)malloc(sizeof(expected));
    size_t i;

    if (!copy) ExitProcess(0xE101);
    memcpy(copy, expected, sizeof(expected));
    if (strlen(copy) != sizeof(expected) - 1) ExitProcess(0xE102);
    for (i = 0; i < sizeof(expected); ++i)
        if (copy[i] != expected[i]) ExitProcess(0xE103);
    free(copy);
    ExitProcess(0x5C21);
}
