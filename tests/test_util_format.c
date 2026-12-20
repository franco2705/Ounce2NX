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
    }
}

int main(void)
{
    test_memcmp();
    char actual[256], expected[256];
    int a = o2n_snprintf(actual, sizeof(actual), "%ld %lld %lu %llu %zu %zd %zx",
                         LONG_MIN, LLONG_MIN, ULONG_MAX, ULLONG_MAX, (size_t)123,
                         (ptrdiff_t)-45, (size_t)0xabcd);
    int b = snprintf(expected, sizeof(expected), "%ld %lld %lu %llu %zu %zd %zx",
                     LONG_MIN, LLONG_MIN, ULONG_MAX, ULLONG_MAX, (size_t)123,
                     (ptrdiff_t)-45, (size_t)0xabcd);
    assert(a == b && strcmp(actual, expected) == 0);
    a = o2n_snprintf(actual, 4, "%llu", ULLONG_MAX);
    b = snprintf(expected, sizeof(expected), "%llu", ULLONG_MAX);
    expected[3] = 0;
    assert(a == b && strcmp(actual, expected) == 0);
}
