/* Host benchmark. Build with:
   gcc -O2 -Iinclude src/common/romfs.c src/common/util.c tests/bench_romfs.c -o /tmp/bench_romfs
   /tmp/bench_romfs
   Timings depend on the host. No game files are used. */
#include "o2n/romfs.h"
#include <stdio.h>
#include <string.h>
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
    /* Measure the fallback on the same entries in reverse order. The
       generated image must have identical metadata regardless of input order. */
    O2nRomfsEntry *reversed = calloc(count, sizeof(*reversed));
    if (!reversed) return 1;
    for (unsigned i = 0; i < count; i++) reversed[i] = entries[count - 1u - i];
    O2nRomfsImage other;
    clock_gettime(CLOCK_MONOTONIC, &a);
    if (o2n_romfs_build(reversed, count, &other, error, sizeof(error))) {
        fprintf(stderr, "%s\n", error);
        return 1;
    }
    clock_gettime(CLOCK_MONOTONIC, &b);
    printf("Reversed input build: %.3f ms\n",
           (b.tv_sec - a.tv_sec) * 1000.0 + (b.tv_nsec - a.tv_nsec) / 1e6);
    if (image.meta_size != other.meta_size ||
        memcmp(image.header, other.header, sizeof(image.header)) ||
        memcmp(image.meta, other.meta, image.meta_size)) return 1;
    o2n_romfs_free(&other);
    free(reversed);
    const char **names = calloc(count, sizeof(*names));
    if (!names) return 1;
    for (unsigned i = 0; i < count; i++) names[i] = paths[i];
    uint64_t checks[2] = {0, 0};
    for (unsigned mode = 0; mode < 2; mode++) {
        clock_gettime(CLOCK_MONOTONIC, &a);
        for (unsigned i = 0; i < 2000; i++) {
            const char *path = paths[(i * 7919u) % count];
            const O2nRomfsFile *file = NULL;
            if (mode) {
                file = o2n_romfs_find_file(&image, names, path);
            } else {
                for (unsigned j = 0; j < image.file_count; j++) {
                    if (!strcmp(names[image.files[j].entry], path)) {
                        file = &image.files[j];
                        break;
                    }
                }
            }
            if (!file) return 1;
            checks[mode] += file->entry;
        }
        clock_gettime(CLOCK_MONOTONIC, &b);
        printf("%s lookup: %.3f ms, checksum %llu\n", mode ? "Binary" : "Linear",
               (b.tv_sec - a.tv_sec) * 1000.0 + (b.tv_nsec - a.tv_nsec) / 1e6,
               (unsigned long long)checks[mode]);
    }
    if (checks[0] != checks[1]) return 1;
    uint64_t span_checks[2] = {0, 0};
    for (unsigned mode = 0; mode < 2; mode++) {
        uint32_t hint = UINT32_MAX;
        clock_gettime(CLOCK_MONOTONIC, &a);
        for (unsigned i = 0; i < 2000000; i++) {
            /* 32 consecutive reads per file, with files visited out of order. */
            unsigned file = ((i / 32u) * 7919u) % image.file_count;
            O2nRomfsSpan span;
            bool ok = o2n_romfs_span_hint(&image, image.files[file].offset + i % 32u,
                                         8, mode ? hint : UINT32_MAX, &span);
            if (!ok || span.kind != O2N_ROMFS_SPAN_FILE) return 1;
            if (mode) hint = span.file;
            span_checks[mode] += span.file + span.file_off;
        }
        clock_gettime(CLOCK_MONOTONIC, &b);
        printf("%s span lookup: %.3f ms, checksum %llu\n", mode ? "Hinted" : "Binary",
               (b.tv_sec - a.tv_sec) * 1000.0 + (b.tv_nsec - a.tv_nsec) / 1e6,
               (unsigned long long)span_checks[mode]);
    }
    if (span_checks[0] != span_checks[1]) return 1;
    uint64_t sequential[2] = {0, 0};
    for (unsigned mode = 0; mode < 2; mode++) {
        uint32_t hint = UINT32_MAX;
        clock_gettime(CLOCK_MONOTONIC, &a);
        for (unsigned i = 0; i < image.file_count * 8u; i++) {
            unsigned file = i % image.file_count;
            O2nRomfsSpan span;
            if (!o2n_romfs_span_hint(&image, image.files[file].offset, 1,
                                      mode ? hint : UINT32_MAX, &span) ||
                span.kind != O2N_ROMFS_SPAN_FILE) return 1;
            hint = span.file;
            sequential[mode] += span.file;
        }
        clock_gettime(CLOCK_MONOTONIC, &b);
        printf("%s sequential spans: %.3f ms, checksum %llu\n", mode ? "Hinted" : "Binary",
               (b.tv_sec - a.tv_sec) * 1000.0 + (b.tv_nsec - a.tv_nsec) / 1e6,
               (unsigned long long)sequential[mode]);
    }
    if (sequential[0] != sequential[1]) return 1;
    free(names);
    o2n_romfs_free(&image);
    free(paths);
    free(entries);
    return 0;
}
