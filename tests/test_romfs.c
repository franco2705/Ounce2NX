/* Host-only coverage of the native RomFS builder and span lookup. */
#include "o2n/romfs.h"

#include <assert.h>
#include <string.h>

int main(void)
{
    O2nRomfsImage img;
    O2nRomfsSpan span;
    char error[128];
    O2nRomfsEntry entries[] = {
        {"folder/a", 3, false}, {"folder/b", 2, false}, {"empty", 0, true}
    };
    assert(o2n_romfs_build(entries, 3, &img, error, sizeof(error)) == 0);
    assert(img.file_count == 2 && img.dir_count == 3);
    assert(o2n_romfs_span(&img, O2N_ROMFS_PARTITION, 100, &span));
    assert(span.kind == O2N_ROMFS_SPAN_FILE && span.len == 3);
    assert(o2n_romfs_span(&img, O2N_ROMFS_PARTITION + 3, 100, &span));
    assert(span.kind == O2N_ROMFS_SPAN_ZERO && span.len == 13);
    assert(!o2n_romfs_span(&img, img.size, 1, &span));
    o2n_romfs_free(&img);

    /* Shared prefixes, explicit directories and input order must produce
       the same filesystem metadata. */
    O2nRomfsEntry sorted[] = {
        {"a", 0, true}, {"a!", 1, false}, {"a/b", 0, true},
        {"a/b/c", 3, false}, {"a/b/d", 4, false}, {"a/z", 2, false}
    };
    O2nRomfsEntry reversed[6];
    for (unsigned i = 0; i < 6; i++) reversed[i] = sorted[5 - i];
    O2nRomfsImage other;
    assert(o2n_romfs_build(sorted, 6, &img, error, sizeof(error)) == 0);
    assert(o2n_romfs_build(reversed, 6, &other, error, sizeof(error)) == 0);
    assert(img.dir_count == other.dir_count && img.file_count == other.file_count);
    assert(img.meta_size == other.meta_size);
    assert(memcmp(img.header, other.header, sizeof(img.header)) == 0);
    assert(memcmp(img.meta, other.meta, img.meta_size) == 0);
    o2n_romfs_free(&img);
    o2n_romfs_free(&other);

    O2nRomfsEntry conflict[] = {{"a/b", 1, false}, {"a", 2, false}};
    assert(o2n_romfs_build(conflict, 2, &img, error, sizeof(error)) < 0);

    const char *bad[] = {"", "/a", "a/", "a//b", ".", "..", "a/../b", "a/./b", NULL};
    for (unsigned i = 0; i < sizeof(bad) / sizeof(bad[0]); i++) {
        O2nRomfsEntry entry = {bad[i], 1, false};
        assert(o2n_romfs_build(&entry, 1, &img, error, sizeof(error)) < 0);
        assert(error[0]);
    }
    O2nRomfsEntry duplicate[] = {{"a", 1, false}, {"a", 2, false}};
    assert(o2n_romfs_build(duplicate, 2, &img, error, sizeof(error)) < 0);
    assert(error[0]);
    assert(o2n_romfs_build(duplicate, 2, &img, NULL, 0) < 0);
    O2nRomfsEntry huge[] = {{"a", UINT64_MAX, false}, {"b", 1, false}};
    assert(o2n_romfs_build(huge, 1, &img, error, sizeof(error)) < 0);
    assert(o2n_romfs_build(huge, 2, &img, error, sizeof(error)) < 0);
}
