/* Host benchmark. Scalar build similar to the game-thread restrictions:
   gcc -O2 -fno-tree-vectorize -fno-tree-loop-distribute-patterns -Iinclude src/common/util.c tests/bench_memset.c -o /tmp/bench_memset
   /tmp/bench_memset
   Results depend on the host and compiler. */
#include "o2n/util.h"
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

static void fill_aligned(void *dst, int value, size_t n)
{
    uint8_t *d = dst, v = (uint8_t)value;
    if (((uintptr_t)d & 7) == 0) {
        uint64_t word = v * 0x0101010101010101ULL;
        while (n >= 8) {
            *(uint64_t *)(void *)d = word;
            d += 8;
            n -= 8;
        }
    }
    while (n--) *d++ = v;
}

int main(void)
{
    uint8_t *dst = malloc(1048592);
    if (!dst) return 1;
    const size_t sizes[] = {32, 128, 4096, 1048576};
    for (size_t k = 0; k < sizeof(sizes) / sizeof(sizes[0]); k++) {
        for (unsigned offset = 0; offset < 2; offset++) {
            for (int mode = 0; mode < 2; mode++) {
                void (*volatile fill)(void *, int, size_t) = mode ? o2n_memset : fill_aligned;
                struct timespec a, b;
                clock_gettime(CLOCK_MONOTONIC, &a);
                for (size_t i = 0; i < 268435456 / sizes[k]; i++) fill(dst + offset, (int)i, sizes[k]);
                clock_gettime(CLOCK_MONOTONIC, &b);
                printf("%zu offset %u %s %.3f ms %u\n", sizes[k], offset,
                       mode ? "aligned words" : "old", (b.tv_sec - a.tv_sec) * 1000.0 +
                       (b.tv_nsec - a.tv_nsec) / 1e6, dst[offset]);
            }
        }
    }
    free(dst);
    return 0;
}
