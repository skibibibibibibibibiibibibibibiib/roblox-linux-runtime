#include "bridge_protocol.h"
#include "compat_win32.h"
#include <atomic>
#include <cerrno>
#include <csignal>
#include <cstdio>
#include <cstring>
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <thread>
#include <unistd.h>
#include <chrono>
#include <vector>

static volatile sig_atomic_t stopping = 0;
static void stop_service(int) { stopping = 1; }
static void serve_slot(CrBridgeSlot *slot) {
    for (;;) {
        if (__atomic_load_n(&slot->state, __ATOMIC_ACQUIRE) != CR_REQUEST) {
            if (stopping) return;
            std::this_thread::sleep_for(std::chrono::milliseconds(1));
            continue;
        }
        __atomic_store_n(&slot->state, CR_BUSY, __ATOMIC_RELAXED);
        auto h = reinterpret_cast<CR_HANDLE>(static_cast<uintptr_t>(slot->handle));
        uint64_t result = 0;
        SetLastError(0);
        switch (slot->operation) {
        case CR_CREATE: {
            auto event = CreateEventW(slot->arg2 ? reinterpret_cast<void *>(1) : nullptr,
                                      slot->arg0 != 0, slot->arg1 != 0, nullptr);
            result = reinterpret_cast<uintptr_t>(event);
            break;
        }
        case CR_SET: result = SetEvent(h); break;
        case CR_RESET: result = ResetEvent(h); break;
        case CR_WAIT: result = WaitForSingleObject(h, static_cast<uint32_t>(slot->arg0)); break;
        case CR_CLOSE: result = CloseHandle(h); break;
        default: SetLastError(87); break;
        }
        slot->result = result;
        slot->error = GetLastError();
        std::printf("operation=%u result=%llu error=%u\n", slot->operation,
                    static_cast<unsigned long long>(result), slot->error);
        std::fflush(stdout);
        __atomic_store_n(&slot->state, CR_DONE, __ATOMIC_RELEASE);
    }
}
int main(int argc, char **argv) {
    if (argc != 2) { std::fprintf(stderr, "Usage: bridge-service NEW_FILE\n"); return 2; }
    int fd = open(argv[1], O_RDWR | O_CREAT | O_EXCL, 0600);
    if (fd < 0) { std::perror("create bridge file"); return 1; }
    if (ftruncate(fd, sizeof(CrBridge)) != 0) {
        std::perror("size bridge file"); close(fd); unlink(argv[1]); return 1;
    }
    void *view = mmap(nullptr, sizeof(CrBridge), PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    close(fd);
    if (view == MAP_FAILED) { std::perror("map bridge file"); unlink(argv[1]); return 1; }
    auto bridge = static_cast<CrBridge *>(view);
    std::memset(bridge, 0, sizeof(*bridge));
    std::signal(SIGTERM, stop_service);
    std::signal(SIGINT, stop_service);
    std::vector<std::thread> workers;
    for (auto &slot : bridge->slot) workers.emplace_back(serve_slot, &slot);
    bridge->slots = CR_BRIDGE_SLOTS;
    __atomic_store_n(&bridge->magic, CR_BRIDGE_MAGIC, __ATOMIC_RELEASE);
    std::puts("bridge-ready"); std::fflush(stdout);
    while (!stopping) std::this_thread::sleep_for(std::chrono::milliseconds(20));
    __atomic_store_n(&bridge->magic, 0u, __ATOMIC_RELEASE);
    // Shutdown is intended after clients finish their calls.
    for (auto &worker : workers) worker.join();
    munmap(view, sizeof(CrBridge));
    unlink(argv[1]);
}
