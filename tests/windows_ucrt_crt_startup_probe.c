#pragma section(".CRT$XIA", read)
#pragma section(".CRT$XIZ", read)
#pragma section(".CRT$XCA", read)
#pragma section(".CRT$XCZ", read)
#pragma section(".CRT$XTA", read)
#pragma section(".CRT$XTZ", read)
#pragma section(".CRT$XCU", read)

__declspec(allocate(".CRT$XIA")) void (*__xi_a)(void) = 0;
__declspec(allocate(".CRT$XIZ")) void (*__xi_z)(void) = 0;
__declspec(allocate(".CRT$XCA")) void (*__xc_a)(void) = 0;
__declspec(allocate(".CRT$XCZ")) void (*__xc_z)(void) = 0;
__declspec(allocate(".CRT$XTA")) void (*__xt_a)(void) = 0;
__declspec(allocate(".CRT$XTZ")) void (*__xt_z)(void) = 0;

static int initialized;

static void run_initializer(void)
{
    initialized = 0x37;
}

__declspec(allocate(".CRT$XCU")) void (__cdecl *const startup_initializer)(void) = run_initializer;

int main(int argc, char **argv)
{
    if (argc < 1 || !argv || !argv[0]) return 0x42;
    return initialized == 0x37 ? 0x41 : 0x42;
}
