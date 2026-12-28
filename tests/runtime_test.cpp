#include "compat_runtime.h"
#include <cassert>
#include <cstring>
#include <iostream>
#include <string>
#include <vector>
int main() {
    auto t = cr_counter();
    assert(cr_counter() >= t && cr_counter_frequency() == 1000000000ULL);
    assert(cr_filetime() > 116444736000000000ULL);
    const std::string original = u8"Hello é 世界 🎮";
    size_t units = 0, bytes = 0;
    assert(cr_utf8_to_utf16(original.data(), original.size(), nullptr, 0, &units) == 0);
    std::vector<uint16_t> wide(units);
    assert(cr_utf8_to_utf16(original.data(), original.size(), wide.data(), wide.size(), &units) == 0);
    assert(cr_utf16_to_utf8(wide.data(), wide.size(), nullptr, 0, &bytes) == 0);
    std::string result(bytes, '\0');
    assert(cr_utf16_to_utf8(wide.data(), wide.size(), result.data(), result.size(), &bytes) == 0);
    assert(result == original);
    uint16_t small[1];
    assert(cr_utf8_to_utf16("ab", 2, small, 1, &units) == -1);
    assert(cr_utf8_to_utf16("\xc0\x80", 2, nullptr, 0, &units) == -1);
    assert(cr_utf8_to_utf16("\xed\xa0\x80", 3, nullptr, 0, &units) == -1);
    assert(cr_utf8_to_utf16("\xf0\x9f", 2, nullptr, 0, &units) == -1);
    uint16_t lone[] = {0xd800};
    assert(cr_utf16_to_utf8(lone, 1, nullptr, 0, &bytes) == -1);
    std::cout << "Runtime tests passed\n";
}
