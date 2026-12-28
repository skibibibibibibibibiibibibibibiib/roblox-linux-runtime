#ifndef COMPAT_RUNTIME_H
#define COMPAT_RUNTIME_H
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
/* Counter ticks are nanoseconds from a monotonic clock. */
uint64_t cr_counter(void);
uint64_t cr_counter_frequency(void);
/* Number of 100 ns intervals since 1601-01-01 UTC. */
uint64_t cr_filetime(void);
/* Strict conversions. Return 0 on success, -1 for invalid input or
   insufficient output capacity. A null output queries required units.
   Lengths exclude terminators. No terminator is appended. */
int cr_utf8_to_utf16(const char *input, size_t length, uint16_t *output,
                     size_t capacity, size_t *written);
int cr_utf16_to_utf8(const uint16_t *input, size_t length, char *output,
                     size_t capacity, size_t *written);
#ifdef __cplusplus
}
#endif
#endif
