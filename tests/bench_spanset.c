/* Compare with the previous implementation:
   git show 47f5374:src/common/spanset.c > /tmp/spanset-before.c
   gcc -O2 -Iinclude /tmp/spanset-before.c tests/bench_spanset.c -o /tmp/span-before
   gcc -O2 -Iinclude src/common/spanset.c tests/bench_spanset.c -o /tmp/span-after
   /tmp/span-before && /tmp/span-after
   Synthetic host benchmark of ascending GPU span insertions. */
#include "o2n/spanset.h"

#include <stdio.h>
#include <string.h>
#include <time.h>

int main(void)
{
    static O2nSpanSet set;
    struct timespec a, b;
    unsigned checksum = 0;
    clock_gettime(CLOCK_MONOTONIC, &a);
    for (unsigned round = 0; round < 100; round++) {
        memset(&set, 0, sizeof(set));
        for (unsigned i = 0; i < O2N_SPANSET_CAP; i++) {
            if (!o2n_spanset_add(&set, 16ull * i, 16ull * i + 8, 1, i)) return 1;
        }
        checksum += set.n;
    }
    clock_gettime(CLOCK_MONOTONIC, &b);
    printf("%.2f ms checksum %u\n", (b.tv_sec - a.tv_sec) * 1000.0 +
           (b.tv_nsec - a.tv_nsec) / 1e6, checksum);
    return checksum != 100 * O2N_SPANSET_CAP;
}
