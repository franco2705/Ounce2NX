/* Synthetic host benchmark, no game files required.
   gcc -O2 -Iinclude src/common/romfs.c src/common/util.c tests/bench_rovl_filter.c -o /tmp/bench_rovl_filter
   /tmp/bench_rovl_filter
   Timings do not measure Switch performance. */
#include "o2n/romfs.h"

#include <stdio.h>
#include <time.h>

int main(void)
{
    O2nRovl ranges[256];
    O2nRovlFilter filter = {0};
    uint64_t expected = 0;
    for (unsigned i = 0; i < 256; i++) {
        ranges[i] = (O2nRovl){i * 389u, 0, 32, i * 32u};
        o2n_rovl_filter_add(&filter, ranges[i].entry);
    }
    for (int mode = 0; mode < 2; mode++) {
        struct timespec a, b;
        uint64_t sum = 0;
        clock_gettime(CLOCK_MONOTONIC, &a);
        for (unsigned i = 0; i < 5000000; i++) {
            unsigned entry = (i * 7919u) % 100000u;
            uint64_t pack = UINT64_MAX;
            uint32_t index = UINT32_MAX;
            if (!mode || o2n_rovl_filter_maybe(&filter, entry)) {
                o2n_rovl_piece(ranges, 256, entry, 8, 16, &pack, &index);
            }
            if (pack != UINT64_MAX) sum += pack + 1;
        }
        clock_gettime(CLOCK_MONOTONIC, &b);
        printf("%s %.2f ms checksum %llu\n", mode ? "filtered" : "binary",
               (b.tv_sec - a.tv_sec) * 1000.0 + (b.tv_nsec - a.tv_nsec) / 1e6,
               (unsigned long long)sum);
        if (!mode) expected = sum;
        else if (sum != expected) return 1;
    }
    return 0;
}
