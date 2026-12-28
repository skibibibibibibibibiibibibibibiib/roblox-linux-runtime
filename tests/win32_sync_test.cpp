#include "compat_win32.h"
#include <atomic>
#include <cassert>
#include <chrono>
#include <iostream>
#include <thread>
#include <vector>
int main() {
    auto manual = CreateEventW(nullptr, 1, 0, nullptr);
    assert(manual && WaitForSingleObject(manual, 0) == CR_WAIT_TIMEOUT);
    std::atomic<int> passed{0};
    std::vector<std::thread> threads;
    for (int i = 0; i < 8; ++i) threads.emplace_back([&] {
        assert(WaitForSingleObject(manual, 2000) == CR_WAIT_OBJECT_0);
        ++passed;
    });
    assert(SetEvent(manual));
    for (auto &t : threads) t.join();
    assert(passed == 8 && WaitForSingleObject(manual, 0) == CR_WAIT_OBJECT_0);
    assert(ResetEvent(manual) && WaitForSingleObject(manual, 0) == CR_WAIT_TIMEOUT);
    assert(CloseHandle(manual));
    assert(!SetEvent(manual) && GetLastError() == 6);
    auto automatic = CreateEventW(nullptr, 0, 1, nullptr);
    assert(WaitForSingleObject(automatic, 0) == CR_WAIT_OBJECT_0);
    assert(WaitForSingleObject(automatic, 0) == CR_WAIT_TIMEOUT);
    std::thread signal([&] {
        std::this_thread::sleep_for(std::chrono::milliseconds(15));
        assert(SetEvent(automatic));
    });
    assert(WaitForSingleObject(automatic, 2000) == CR_WAIT_OBJECT_0);
    signal.join();
    assert(CloseHandle(automatic));
    SetLastError(123);
    std::thread tls([] { assert(GetLastError() == 0); SetLastError(456); });
    tls.join();
    assert(GetLastError() == 123);
    assert(!CreateEventW(nullptr, 0, 0, reinterpret_cast<const uint16_t *>(1)));
    assert(GetLastError() == 87);
    auto bench = CreateEventW(nullptr, 1, 1, nullptr);
    auto start = std::chrono::steady_clock::now();
    for (int i = 0; i < 100000; ++i) assert(WaitForSingleObject(bench, 0) == 0);
    auto elapsed = std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now() - start).count();
    assert(CloseHandle(bench));
    std::cout << "Win64 ABI synchronization tests passed; 100000 waits: " << elapsed << " us\n";
}
