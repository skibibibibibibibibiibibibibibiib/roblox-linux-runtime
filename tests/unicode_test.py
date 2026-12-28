import ctypes as c
import random

lib = c.CDLL("./build/libcompat_runtime.so")
lib.cr_utf8_to_utf16.argtypes = [c.c_char_p, c.c_size_t, c.POINTER(c.c_uint16), c.c_size_t, c.POINTER(c.c_size_t)]
lib.cr_utf16_to_utf8.argtypes = [c.POINTER(c.c_uint16), c.c_size_t, c.c_char_p, c.c_size_t, c.POINTER(c.c_size_t)]
rng = random.Random(42)
for _ in range(500):
    points = [rng.randrange(0x110000) for _ in range(30)]
    value = "".join(chr(p) for p in points if not 0xd800 <= p <= 0xdfff)
    raw = value.encode("utf-8")
    expected = value.encode("utf-16-le")
    n = c.c_size_t()
    assert lib.cr_utf8_to_utf16(raw, len(raw), None, 0, c.byref(n)) == 0
    wide = (c.c_uint16 * n.value)()
    assert lib.cr_utf8_to_utf16(raw, len(raw), wide, len(wide), c.byref(n)) == 0
    assert bytes(wide) == expected
    assert lib.cr_utf16_to_utf8(wide, len(wide), None, 0, c.byref(n)) == 0
    result = c.create_string_buffer(n.value)
    assert lib.cr_utf16_to_utf8(wide, len(wide), result, len(result), c.byref(n)) == 0
    assert result.raw == raw
print("Unicode reference tests passed")
