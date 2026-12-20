/* Host benchmark. Build with:
   gcc -O2 -Iinclude src/common/romfs.c src/common/util.c tests/bench_romfs.c -o /tmp/bench_romfs
   /tmp/bench_romfs
   Timings depend on the host. No game files are used. */
#include "o2n/romfs.h"
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <sys/resource.h>

int main(void)
{
    const unsigned count = 100000;
    O2nRomfsEntry *entries = calloc(count, sizeof(*entries));
    char (*paths)[64] = calloc(count, sizeof(*paths));
    if (!entries || !paths) return 1;
    for (unsigned i = 0; i < count; i++) {
        snprintf(paths[i], sizeof(paths[i]), "world/%03u/area/%03u/file%06u.bin",
                 i / 1000, (i / 10) % 100, i);
        entries[i] = (O2nRomfsEntry){paths[i], 100, false};
    }
    struct timespec a, b;
    O2nRomfsImage image;
    char error[128];
    clock_gettime(CLOCK_MONOTONIC, &a);
    if (o2n_romfs_build(entries, count, &image, error, sizeof(error))) {
        fprintf(stderr, "%s\n", error);
        return 1;
    }
    clock_gettime(CLOCK_MONOTONIC, &b);
    printf("%u files, %u directories, %.3f ms\n", image.file_count, image.dir_count,
           (b.tv_sec - a.tv_sec) * 1000.0 + (b.tv_nsec - a.tv_nsec) / 1e6);
    struct rusage usage;
    if (getrusage(RUSAGE_SELF, &usage) == 0) {
        printf("Peak RSS: %ld (KiB on Linux)\n", usage.ru_maxrss);
    }
    o2n_romfs_free(&image);
    free(paths);
    free(entries);
    return 0;
}
