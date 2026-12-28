/* Ordinary key open/create/metadata/close probe. It never reads registry values. */
typedef unsigned long DWORD;
typedef long LSTATUS;
typedef void *HKEY;
typedef HKEY *PHKEY;
typedef const unsigned short *LPCWSTR;
typedef unsigned long REGSAM;

#define HKEY_CURRENT_USER ((HKEY)(unsigned long long)0x80000001u)
#define KEY_QUERY_VALUE 0x0001u
#define REG_OPTION_NON_VOLATILE 0u

__declspec(dllimport) LSTATUS __stdcall RegOpenKeyW(
    HKEY, LPCWSTR, PHKEY);
__declspec(dllimport) LSTATUS __stdcall RegOpenKeyExW(
    HKEY, LPCWSTR, DWORD, REGSAM, PHKEY);
__declspec(dllimport) LSTATUS __stdcall RegCreateKeyW(
    HKEY, LPCWSTR, PHKEY);
__declspec(dllimport) LSTATUS __stdcall RegCreateKeyExW(
    HKEY, LPCWSTR, DWORD, unsigned short *, DWORD, REGSAM, const void *, PHKEY,
    DWORD *);
__declspec(dllimport) LSTATUS __stdcall RegQueryInfoKeyW(
    HKEY, unsigned short *, DWORD *, DWORD *, DWORD *, DWORD *, DWORD *,
    DWORD *, DWORD *, DWORD *, DWORD *, void *);
__declspec(dllimport) LSTATUS __stdcall RegCloseKey(HKEY);
__declspec(dllimport) __declspec(noreturn) void __stdcall ExitProcess(unsigned int);

static const unsigned short wine_key[] = {
    'S','o','f','t','w','a','r','e','\\','W','i','n','e',0
};
static const unsigned short missing_key[] = {
    'S','o','f','t','w','a','r','e','\\','R','o','b','l','o','x','L','i','n','u','x',
    'R','u','n','t','i','m','e','P','r','o','b','e','M','i','s','s','i','n','g',0
};

static void fail(void) { ExitProcess(0x51b1u); }

void entry(void) {
    HKEY key = 0;
    DWORD disposition = 0;
    if (RegOpenKeyW(HKEY_CURRENT_USER, wine_key, &key) != 0 || !key) fail();
    if (RegQueryInfoKeyW(key, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0) != 0) fail();
    if (RegCloseKey(key) != 0) fail();

    key = 0;
    if (RegOpenKeyExW(HKEY_CURRENT_USER, wine_key, 0, KEY_QUERY_VALUE, &key) != 0 ||
        !key) fail();
    if (RegCloseKey(key) != 0) fail();

    key = 0;
    if (RegOpenKeyExW(HKEY_CURRENT_USER, missing_key, 0, KEY_QUERY_VALUE, &key) != 2)
        fail();

    key = 0;
    if (RegCreateKeyW(HKEY_CURRENT_USER, wine_key, &key) != 0 || !key) fail();
    if (RegCloseKey(key) != 0) fail();

    key = 0;
    if (RegCreateKeyExW(HKEY_CURRENT_USER, wine_key, 0, 0,
                        REG_OPTION_NON_VOLATILE, KEY_QUERY_VALUE, 0, &key,
                        &disposition) != 0 || !key || disposition != 2u) fail();
    if (RegCloseKey(key) != 0) fail();

    ExitProcess(0x51b0u);
}
