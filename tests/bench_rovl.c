/* Host benchmark, no game data.
   gcc -O2 -Iinclude src/common/romfs.c src/common/util.c tests/bench_rovl.c -o /tmp/bench_rovl
   /tmp/bench_rovl */
#include "o2n/romfs.h"
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

int main(void)
{
    const unsigned count = 100000, queries = 20000;
    O2nRovl *ranges = calloc(count, sizeof(*ranges));
    if (!ranges) return 1;
    for (unsigned i = 0; i < count; i++) {
        ranges[i] = (O2nRovl){i / 2, (i % 2) * 100, 50, (uint64_t)i * 50};
    }
    uint32_t state = 12345, index;
    uint64_t pack, sum = 0;
    struct timespec a, b;
    clock_gettime(CLOCK_MONOTONIC, &a);
    for (unsigned i = 0; i < queries; i++) {
        state = state * 1664525u + 1013904223u;
        sum += o2n_rovl_piece(ranges, count, (state >> 8) % (count / 2), 110, 20, &pack, &index);
        sum += pack;
    }
    clock_gettime(CLOCK_MONOTONIC, &b);
    printf("%u queries, %.3f ms, checksum %llu\n", queries,
           (b.tv_sec - a.tv_sec) * 1000.0 + (b.tv_nsec - a.tv_nsec) / 1e6,
           (unsigned long long)sum);
    free(ranges);
    return 0;
}
