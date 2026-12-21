/* gcc -O2 -Iinclude tests/bench_ctl_hash.c -o /tmp/bench_ctl_hash
   /tmp/bench_ctl_hash
   Synthetic host timings. */
#include "o2n/ctl_hash.h"

#include <stdio.h>
#include <string.h>
#include <time.h>

static volatile uint64_t variant_sink;

/* Previous implementation, computing both hashes on every lookup. */
static void previous(const uint8_t head[0x48], uint64_t *hash, uint64_t *idless)
{
    const uint64_t prime = UINT64_C(0x100000001b3);
    uint64_t h = UINT64_C(0xcbf29ce484222325);
    for (unsigned i = 0; i < 0x20; i++) h = (h ^ head[i]) * prime;
    uint64_t same = h * UINT64_C(0x4efe15c813151841);
    for (unsigned i = 0x20; i < 0x30; i++) h = (h ^ head[i]) * prime;
    for (unsigned i = 0x30; i < 0x48; i++) {
        h = (h ^ head[i]) * prime;
        same = (same ^ head[i]) * prime;
    }
    *hash = h;
    *idless = same;
}

int main(void)
{
    uint8_t head[0x48] = {0};
    uint64_t sums[2] = {0};
    for (unsigned mode = 0; mode < 2; mode++) {
        struct timespec a, b;
        clock_gettime(CLOCK_MONOTONIC, &a);
        for (unsigned i = 0; i < 1000000; i++) {
            head[1] = (uint8_t)i;
            head[36] = (uint8_t)(i >> 8);
            uint64_t hash;
            if (mode) {
                hash = o2n_ctl_hash(head);
                /* A cache hit needs only the primary hash. */
            } else {
                uint64_t same;
                previous(head, &hash, &same);
                variant_sink = same;
            }
            sums[mode] += hash;

        }
        clock_gettime(CLOCK_MONOTONIC, &b);
        printf("%s %.2f ms, checksum %llu\n", mode ? "Primary only" : "Both hashes",
               (b.tv_sec - a.tv_sec) * 1000. + (b.tv_nsec - a.tv_nsec) / 1e6,
               (unsigned long long)sums[mode]);
    }
    return sums[0] != sums[1];
}
