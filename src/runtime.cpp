#include "compat_runtime.h"
#include <chrono>
#include <limits>

extern "C" uint64_t cr_counter(void) {
    using namespace std::chrono;
    return duration_cast<nanoseconds>(steady_clock::now().time_since_epoch()).count();
}
extern "C" uint64_t cr_counter_frequency(void) { return 1000000000ULL; }
extern "C" uint64_t cr_filetime(void) {
    using namespace std::chrono;
    auto ticks = duration_cast<duration<int64_t, std::ratio<1, 10000000>>>(
        system_clock::now().time_since_epoch()).count();
    return static_cast<uint64_t>(ticks + 116444736000000000LL);
}

extern "C" int cr_utf8_to_utf16(const char *in, size_t n, uint16_t *out,
                                  size_t cap, size_t *written) {
    if ((!in && n) || !written) return -1;
    size_t i = 0, count = 0;
    while (i < n) {
        uint32_t c = static_cast<unsigned char>(in[i++]);
        unsigned extra = 0;
        uint32_t minimum = 0;
        if (c < 0x80) {}
        else if (c >= 0xc2 && c <= 0xdf) { c &= 31; extra = 1; minimum = 0x80; }
        else if (c >= 0xe0 && c <= 0xef) { c &= 15; extra = 2; minimum = 0x800; }
        else if (c >= 0xf0 && c <= 0xf4) { c &= 7; extra = 3; minimum = 0x10000; }
        else return -1;
        if (n - i < extra) return -1;
        for (unsigned j = 0; j < extra; ++j) {
            unsigned b = static_cast<unsigned char>(in[i++]);
            if ((b & 0xc0) != 0x80) return -1;
            c = (c << 6) | (b & 63);
        }
        if (c < minimum || c > 0x10ffff || (c >= 0xd800 && c <= 0xdfff)) return -1;
        size_t units = c < 0x10000 ? 1 : 2;
        if (out && (count > cap || units > cap - count)) return -1;
        if (out) {
            if (units == 1) out[count] = static_cast<uint16_t>(c);
            else {
                c -= 0x10000;
                out[count] = static_cast<uint16_t>(0xd800 + (c >> 10));
                out[count + 1] = static_cast<uint16_t>(0xdc00 + (c & 1023));
            }
        }
        count += units;
    }
    *written = count;
    return 0;
}

extern "C" int cr_utf16_to_utf8(const uint16_t *in, size_t n, char *out,
                                  size_t cap, size_t *written) {
    if ((!in && n) || !written) return -1;
    size_t i = 0, count = 0;
    while (i < n) {
        uint32_t c = in[i++];
        if (c >= 0xd800 && c <= 0xdbff) {
            if (i == n || in[i] < 0xdc00 || in[i] > 0xdfff) return -1;
            c = 0x10000 + ((c - 0xd800) << 10) + (in[i++] - 0xdc00);
        } else if (c >= 0xdc00 && c <= 0xdfff) return -1;
        size_t units = c < 0x80 ? 1 : c < 0x800 ? 2 : c < 0x10000 ? 3 : 4;
        if (out && (count > cap || units > cap - count)) return -1;
        if (out) {
            if (units == 1) out[count] = static_cast<char>(c);
            else {
                uint32_t v = c;
                for (size_t j = units - 1; j > 0; --j) {
                    out[count + j] = static_cast<char>(0x80 | (v & 63));
                    v >>= 6;
                }
                const unsigned prefix[] = {0, 0, 0xc0, 0xe0, 0xf0};
                out[count] = static_cast<char>(prefix[units] | v);
            }
        }
        count += units;
    }
    *written = count;
    return 0;
}
