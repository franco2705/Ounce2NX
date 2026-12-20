/* Compare supported integer formats with the host C library. */
#include "o2n/util.h"

#include <assert.h>
#include <limits.h>
#include <stdio.h>
#include <string.h>

int main(void)
{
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
