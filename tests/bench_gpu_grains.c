/* Synthetic host benchmark of the GPU-copy diagnostic filter.
   gcc -O2 -Iinclude tests/bench_gpu_grains.c -o /tmp/bench_gpu_grains
   /tmp/bench_gpu_grains */
#include "o2n/gpu_grains.h"

#include <stdio.h>
#include <time.h>

typedef struct { uint64_t addr, size; } Range;
static Range ranges[4096];

__attribute__((noinline)) static unsigned find_range(uint64_t addr)
{
    for (unsigned i = 0; i < 4096; i++) {
        if (addr >= ranges[i].addr && addr - ranges[i].addr < ranges[i].size) return i + 1;
    }
    return 0;
}

int main(void)
{
    O2nGpuGrains filter = {0};
    for (unsigned i = 0; i < 4096; i++) {
        ranges[i] = (Range){UINT64_C(1) << 30 | (uint64_t)i * 4096, 1024};
        o2n_gpu_grains_note(&filter, ranges[i].addr, ranges[i].size);
    }
    unsigned sums[2] = {0};
    for (unsigned mode = 0; mode < 2; mode++) {
        struct timespec a, b;
        clock_gettime(CLOCK_MONOTONIC, &a);
        for (unsigned i = 0; i < 100000; i++) {
            uint64_t addr = i % 100 == 0 ? ranges[i % 4096].addr :
                (UINT64_C(1) << 36) + (uint64_t)(i % 64) * 4096;
            if (!mode || o2n_gpu_grains_maybe(&filter, addr, 16)) sums[mode] += find_range(addr);
        }
        clock_gettime(CLOCK_MONOTONIC, &b);
        printf("%s %.2f ms checksum %u\n", mode ? "Filtered" : "Scan",
               (b.tv_sec - a.tv_sec) * 1000.0 + (b.tv_nsec - a.tv_nsec) / 1e6, sums[mode]);
    }
    return sums[0] != sums[1];
}
