/* Compare supported integer formats with the host C library. */
#include "o2n/util.h"

#include <assert.h>
#include <limits.h>
#include <stdio.h>
#include <string.h>

static int sign(int n)
{
    return (n > 0) - (n < 0);
}

static void test_memset(void)
{
    unsigned char actual[160], expected[160];
    const int values[] = {0, 1, 0x80, 0x123, -1};
    for (size_t offset = 0; offset < 16; offset++) {
        for (size_t n = 0; n <= 128; n++) {
            for (size_t k = 0; k < sizeof(values) / sizeof(values[0]); k++) {
                memset(actual, 0x5a, sizeof(actual));
                memset(expected, 0x5a, sizeof(expected));
                memset(expected + offset, values[k], n);
                o2n_memset(actual + offset, values[k], n);
                assert(memcmp(actual, expected, sizeof(actual)) == 0);
            }
        }
    }
}

static void test_memcpy(void)
{
    unsigned char src[160], dst[160], expected[160];
    for (size_t i = 0; i < sizeof(src); i++) src[i] = (unsigned char)(i * 37);
    for (size_t a = 0; a < 16; a++) {
        for (size_t b = 0; b < 16; b++) {
            for (size_t n = 0; n <= 128; n++) {
                memset(dst, 0xa5, sizeof(dst));
                memset(expected, 0xa5, sizeof(expected));
                memcpy(expected + b, src + a, n);
                o2n_memcpy(dst + b, src + a, n);
                assert(memcmp(dst, expected, sizeof(dst)) == 0);
            }
        }
    }
}

static void test_memcmp(void)
{
    unsigned char a[112], b[112];
    for (size_t i = 0; i < sizeof(a); i++) {
        a[i] = (unsigned char)(i * 37);
    }
    for (size_t offset = 0; offset < 8; offset++) {
        memcpy(b, a, sizeof(a));
        for (size_t n = 0; n <= 96; n++) {
            assert(o2n_memcmp(a + offset, b + offset, n) == 0);
            if (n) {
                size_t at = offset + n - 1;
                b[at] ^= 0xff;
                assert(sign(o2n_memcmp(a + offset, b + offset, n)) ==
                       sign(memcmp(a + offset, b + offset, n)));
                b[at] ^= 0xff;
            }
        }
        /* A mismatch in any word of an unrolled block must retain byte order. */
        for (size_t at = 0; at < 96; at++) {
            b[offset + at] ^= 0x80;
            assert(sign(o2n_memcmp(a + offset, b + offset, 96)) ==
                   sign(memcmp(a + offset, b + offset, 96)));
            b[offset + at] ^= 0x80;
        }
    }
}

int main(void)
{
    assert(o2n_range_fits(0, 0, 0));
    assert(o2n_range_fits(10, 0, 10));
    assert(o2n_range_fits(8, 2, 10));
    assert(!o2n_range_fits(8, 3, 10));
    assert(!o2n_range_fits(11, 0, 10));
    assert(!o2n_range_fits(UINT64_MAX - 1, 4, UINT64_MAX));
    assert(o2n_range_fits(UINT64_MAX - 1, 1, UINT64_MAX));
    test_memset();
    test_memcpy();
    test_memcmp();
    char actual[256], expected[256];
    int a = o2n_snprintf(actual, sizeof(actual), "%ld %lld %lu %llu %zu %zd %zx",
                         LONG_MIN, LLONG_MIN, ULONG_MAX, ULLONG_MAX, (size_t)123,
                         (ptrdiff_t)-45, (size_t)0xabcd);
    int b = snprintf(expected, sizeof(expected), "%ld %lld %lu %llu %zu %zd %zx",
                     LONG_MIN, LLONG_MIN, ULONG_MAX, ULLONG_MAX, (size_t)123,
                     (ptrdiff_t)-45, (size_t)0xabcd);
    assert(a == b && strcmp(actual, expected) == 0);
    a = o2n_snprintf(actual, sizeof(actual), "[%*s][%*d]", -8, "abc", -6, 42);
    b = snprintf(expected, sizeof(expected), "[%*s][%*d]", -8, "abc", -6, 42);
    assert(a == b && strcmp(actual, expected) == 0);
    /* Exercise oversized formats without the compiler's printf diagnostics. */
    int (*volatile format)(char *, size_t, const char *, ...) = o2n_snprintf;
    a = format(actual, 4, "%999999999999999999999u", 1u);
    assert(a == INT_MAX && strcmp(actual, "   ") == 0);
    a = format(actual, 4, "%*s", INT_MIN, "abc");
    assert(a == INT_MAX && strcmp(actual, "abc") == 0);
    a = o2n_snprintf(actual, 4, "%llu", ULLONG_MAX);
    b = snprintf(expected, sizeof(expected), "%llu", ULLONG_MAX);
    expected[3] = 0;
    assert(a == b && strcmp(actual, expected) == 0);
}
