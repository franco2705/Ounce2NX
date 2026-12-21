/* Host benchmark. For scalar code generation:
   gcc -O2 -fno-tree-vectorize -Iinclude src/common/util.c tests/bench_memcpy.c -o /tmp/bench_memcpy
   /tmp/bench_memcpy
   Timings depend on the host and compiler. */
#include "o2n/util.h"
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

static void copy_words(void *dst, const void *src, size_t n)
{
    uint8_t *d = dst;
    const uint8_t *s = src;
    while (n >= 8) {
        uint64_t v;
        __builtin_memcpy(&v, s, 8);
        __builtin_memcpy(d, &v, 8);
        d += 8;
        s += 8;
        n -= 8;
    }
    while (n--) *d++ = *s++;
}

int main(void)
{
    uint8_t *src = malloc(1048592), *dst = malloc(1048592);
    if (!src || !dst) return 1;
    for (size_t i = 0; i < 1048592; i++) src[i] = (uint8_t)i;
    const size_t sizes[] = {32, 128, 4096, 1048576};
    for (size_t k = 0; k < sizeof(sizes) / sizeof(sizes[0]); k++) {
        for (int mode = 0; mode < 2; mode++) {
            void (*volatile copy)(void *, const void *, size_t) = mode ? o2n_memcpy : copy_words;
            struct timespec a, b;
            clock_gettime(CLOCK_MONOTONIC, &a);
            for (size_t i = 0; i < 268435456 / sizes[k]; i++) copy(dst + 1, src + 3, sizes[k]);
            clock_gettime(CLOCK_MONOTONIC, &b);
            printf("%zu bytes %s %.3f ms %u\n", sizes[k], mode ? "unrolled" : "word loop",
                   (b.tv_sec - a.tv_sec) * 1000.0 + (b.tv_nsec - a.tv_nsec) / 1e6, dst[1]);
        }
    }
    free(src);
    free(dst);
    return 0;
}
