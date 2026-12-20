/* Host benchmark, no timing thresholds.
   gcc -O2 -Iinclude src/common/util.c tests/bench_memcmp.c -o /tmp/bench_memcmp
   /tmp/bench_memcmp
   Results depend on the host CPU and compiler. */
#include "o2n/util.h"

#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <time.h>

static int byte_compare(const void *a, const void *b, size_t n)
{
    const unsigned char *x = a, *y = b;
    for (size_t i = 0; i < n; i++) {
        if (x[i] != y[i]) {
            return x[i] < y[i] ? -1 : 1;
        }
    }
    return 0;
}

static int word_compare(const void *a, const void *b, size_t n)
{
    const unsigned char *x = a, *y = b;
    while (n >= 8) {
        uint64_t u, v;
        __builtin_memcpy(&u, x, 8);
        __builtin_memcpy(&v, y, 8);
        if (u != v) break;
        x += 8;
        y += 8;
        n -= 8;
    }
    return byte_compare(x, y, n);
}

static double measure(int (*compare)(const void *, const void *, size_t),
                      const unsigned char *a, const unsigned char *b, size_t n)
{
    int (*volatile call)(const void *, const void *, size_t) = compare;
    size_t repetitions = 100000000 / n;
    struct timespec start, end;
    volatile int result = 0;
    clock_gettime(CLOCK_MONOTONIC, &start);
    for (size_t i = 0; i < repetitions; i++) {
        result += call(a, b, n);
    }
    clock_gettime(CLOCK_MONOTONIC, &end);
    (void)result;
    double ns = (end.tv_sec - start.tv_sec) * 1e9 + end.tv_nsec - start.tv_nsec;
    return ns / repetitions;
}

int main(void)
{
    static unsigned char a[4096], b[4096];
    const size_t sizes[] = {4, 32, 256, 4096};
    memcpy(b, a, sizeof(a));
    for (size_t i = 0; i < sizeof(sizes) / sizeof(sizes[0]); i++) {
        size_t n = sizes[i];
        printf("%zu bytes: byte %.2f ns, word %.2f ns, o2n %.2f ns\n", n,
               measure(byte_compare, a, b, n), measure(word_compare, a, b, n),
               measure(o2n_memcmp, a, b, n));
    }
}
