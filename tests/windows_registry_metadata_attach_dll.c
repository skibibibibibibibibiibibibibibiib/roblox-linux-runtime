/* Trace calibration: metadata-only registry calls during an ordinary DLL attach. */
typedef unsigned long DWORD;
typedef long LSTATUS;
typedef void *HKEY;
typedef HKEY *PHKEY;
typedef const unsigned short *LPCWSTR;
typedef unsigned long REGSAM;

#define HKEY_CURRENT_USER ((HKEY)(unsigned long long)0x80000001u)
#define KEY_QUERY_VALUE 0x0001u

__declspec(dllimport) LSTATUS __stdcall RegOpenKeyExW(
    HKEY, LPCWSTR, DWORD, REGSAM, PHKEY);
__declspec(dllimport) LSTATUS __stdcall RegQueryInfoKeyW(
    HKEY, unsigned short *, DWORD *, DWORD *, DWORD *, DWORD *, DWORD *,
    DWORD *, DWORD *, DWORD *, DWORD *, void *);
__declspec(dllimport) LSTATUS __stdcall RegCloseKey(HKEY);

static const unsigned short existing_key[] = {
    'S','o','f','t','w','a','r','e','\\','W','i','n','e',0
};
static const unsigned short missing_key[] = {
    'S','o','f','t','w','a','r','e','\\','R','o','b','l','o','x','L','i','n','u','x',
    'R','u','n','t','i','m','e','P','r','o','b','e','M','i','s','s','i','n','g',0
};

static DWORD probe_status = 1;

__declspec(dllexport) DWORD __stdcall RegistryMetadataAttachProbe(void) {
    return probe_status;
}

int __stdcall DllMain(void *module, DWORD reason, void *reserved) {
    (void)module;
    (void)reserved;
    if (reason != 1) return 1;

    HKEY key = 0;
    if (RegOpenKeyExW(HKEY_CURRENT_USER, existing_key, 0, KEY_QUERY_VALUE, &key) != 0 ||
        !key) return 1;
    if (RegQueryInfoKeyW(key, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0) != 0) {
        (void)RegCloseKey(key);
        return 1;
    }
    if (RegCloseKey(key) != 0) return 1;

    key = 0;
    if (RegOpenKeyExW(HKEY_CURRENT_USER, missing_key, 0, KEY_QUERY_VALUE, &key) != 2)
        return 1;
    probe_status = 0;
    return 1;
}
