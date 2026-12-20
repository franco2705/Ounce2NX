/* gcc -O2 -Iinclude tests/bench_ctl_hash.c -o /tmp/bench_ctl_hash
   /tmp/bench_ctl_hash
   Synthetic host timings. */
#include "o2n/ctl_hash.h"

#include <stdio.h>
#include <string.h>
#include <time.h>

static uint64_t reference(const uint8_t *p)
{
    uint64_t h = UINT64_C(0xcbf29ce484222325);
    for (unsigned i = 0; i < 0x48; i++) h = (h ^ p[i]) * UINT64_C(0x100000001b3);
    return h;
}

int main(void)
{
    uint8_t head[0x48] = {0}, copy[0x48];
    uint64_t sums[2] = {0};
    for (unsigned mode = 0; mode < 2; mode++) {
        struct timespec a, b;
        clock_gettime(CLOCK_MONOTONIC, &a);
        for (unsigned i = 0; i < 1000000; i++) {
            head[1] = (uint8_t)i;
            head[36] = (uint8_t)(i >> 8);
            uint64_t hash, same;
            if (mode) {
                o2n_ctl_hashes(head, &hash, &same);
            } else {
                memcpy(copy, head, sizeof(copy));
                memset(copy + 0x20, 0, 0x10);
                hash = reference(head);
                same = reference(copy);
            }
            sums[mode] += hash ^ same;
        }
        clock_gettime(CLOCK_MONOTONIC, &b);
        printf("%s %.2f ms, checksum %llu\n", mode ? "Shared prefix" : "Reference",
               (b.tv_sec - a.tv_sec) * 1000. + (b.tv_nsec - a.tv_nsec) / 1e6,
               (unsigned long long)sums[mode]);
    }
    return sums[0] != sums[1];
}
