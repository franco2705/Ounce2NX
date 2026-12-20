/* Portable SHA-256 finalization benchmark. Switch uses libnx's implementation.
   git show 9e2aff6:src/common/codec.c > /tmp/codec-before.c
   gcc -O2 -Iinclude /tmp/codec-before.c src/common/util.c tests/bench_sha_padding.c -o /tmp/sha-before
   gcc -O2 -Iinclude src/common/codec.c src/common/util.c tests/bench_sha_padding.c -o /tmp/sha-after
   /tmp/sha-before && /tmp/sha-after */
#include "o2n/codec.h"

#include <stdio.h>
#include <time.h>

int main(void)
{
    uint8_t data[72] = {0}, digest[32];
    unsigned checksum = 0;
    struct timespec a, b;
    clock_gettime(CLOCK_MONOTONIC, &a);
    for (unsigned i = 0; i < 1000000; i++) {
        data[0] = (uint8_t)i;
        o2n_sha256(data, sizeof(data), digest);
        checksum += digest[0];
    }
    clock_gettime(CLOCK_MONOTONIC, &b);
    printf("%.2f ms checksum %u\n", (b.tv_sec - a.tv_sec) * 1000.0 +
           (b.tv_nsec - a.tv_nsec) / 1e6, checksum);
    return 0;
}
