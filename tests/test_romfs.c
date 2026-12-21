/* Host-only coverage of the native RomFS builder and span lookup. */
#include "o2n/romfs.h"
#include "o2n/util.h"

#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void test_overlay_lookup(void)
{
    O2nRovlFilter filter = {0};
    for (uint32_t i = 0; i < 256; i++) {
        assert(!o2n_rovl_filter_maybe(&filter, i));
        o2n_rovl_filter_add(&filter, i);
    }
    for (uint32_t i = 0; i < 256; i++) {
        assert(o2n_rovl_filter_maybe(&filter, i));
        assert(o2n_rovl_filter_maybe(&filter, i + O2N_ROVL_FILTER_WORDS * 64u));
    }
    assert(!o2n_rovl_filter_maybe(&filter, 256));
    O2nRovl ranges[100];
    for (unsigned i = 0; i < 100; i++) {
        ranges[i] = (O2nRovl){i / 4, (i % 4) * 20, 7, (uint64_t)i * 100};
    }
    for (uint32_t entry = 0; entry < 28; entry++) {
        for (uint64_t off = 0; off < 90; off++) {
            for (uint64_t len = 1; len <= 30; len += 7) {
                uint64_t expected_len = len, expected_pack = UINT64_MAX, pack;
                uint32_t expected_index = UINT32_MAX, index;
                for (uint32_t i = 0; i < 100; i++) {
                    const O2nRovl *r = &ranges[i];
                    if (r->entry != entry || r->offset + r->length <= off) continue;
                    if (r->offset >= off + len) break;
                    if (r->offset > off) {
                        expected_len = r->offset - off;
                    } else {
                        uint64_t in = off - r->offset;
                        expected_pack = r->data + in;
                        expected_index = i;
                        if (r->length - in < len) expected_len = r->length - in;
                    }
                    break;
                }
                assert(o2n_rovl_piece(ranges, 100, entry, off, len, &pack, &index) == expected_len);
                assert(pack == expected_pack && index == expected_index);
                const uint32_t hints[] = {0, 13, 50, 99, 100, UINT32_MAX, expected_index};
                for (unsigned h = 0; h < sizeof(hints) / sizeof(hints[0]); h++) {
                    assert(o2n_rovl_piece_hint(ranges, 100, entry, off, len, hints[h],
                                                &pack, &index) == expected_len);
                    assert(pack == expected_pack && index == expected_index);
                }
            }
        }
    }
}

static int compare_entries(const void *a, const void *b)
{
    return strcmp(((const O2nRomfsEntry *)a)->path, ((const O2nRomfsEntry *)b)->path);
}

static void test_shuffled_build(void)
{
    enum { COUNT = 1024 };
    static char paths[COUNT][64];
    static const char *names[COUNT], *shuffled_names[COUNT];
    static O2nRomfsEntry ordered[COUNT], shuffled[COUNT];
    uint32_t random = 12345;
    for (unsigned i = 0; i < COUNT; i++) {
        snprintf(paths[i], sizeof(paths[i]), "group%u/%c%u/file%04u.bin",
                 i % 17, "!-az"[i % 4], i % 11, i);
        ordered[i] = (O2nRomfsEntry){paths[i], i + 1, false};
    }
    qsort(ordered, COUNT, sizeof(ordered[0]), compare_entries);
    for (unsigned i = 0; i < COUNT; i++) names[i] = ordered[i].path;
    memcpy(shuffled, ordered, sizeof(ordered));
    for (unsigned i = COUNT - 1; i > 0; i--) {
        random = random * 1664525u + 1013904223u;
        unsigned j = random % (i + 1);
        O2nRomfsEntry tmp = shuffled[i];
        shuffled[i] = shuffled[j];
        shuffled[j] = tmp;
    }
    for (unsigned i = 0; i < COUNT; i++) shuffled_names[i] = shuffled[i].path;
    O2nRomfsImage a, b;
    char error[128];
    assert(o2n_romfs_build(ordered, COUNT, &a, error, sizeof(error)) == 0);
    assert(o2n_romfs_build(shuffled, COUNT, &b, error, sizeof(error)) == 0);
    assert(a.meta_size == b.meta_size && a.size == b.size);
    assert(memcmp(a.header, b.header, sizeof(a.header)) == 0);
    assert(memcmp(a.meta, b.meta, a.meta_size) == 0);
    for (unsigned i = 0; i < COUNT; i++) {
        const O2nRomfsFile *x = o2n_romfs_find_file(&a, names, paths[i]);
        const O2nRomfsFile *y = o2n_romfs_find_file(&b, shuffled_names, paths[i]);
        assert(x && y && x->size == i + 1 && y->size == x->size && y->offset == x->offset);
    }
    o2n_romfs_free(&a);
    o2n_romfs_free(&b);
}

/* Prefixes that end at a component boundary, a partial component, or
   an explicit directory must all produce the same tree in either order. */
static void test_prefix_boundaries(void)
{
    O2nRomfsEntry entries[] = {
        {"a", 0, true}, {"a-/x", 1, false}, {"a/b", 0, true},
        {"a/b/c", 2, false}, {"a/bb/c", 3, false}, {"a0/x", 4, false},
        {"a/b/d", 5, false}, {"a-/y", 6, false}, {"z", 7, false}
    };
    enum { N = sizeof(entries) / sizeof(entries[0]) };
    O2nRomfsEntry reversed[N];
    const char *names[N];
    for (unsigned i = 0; i < N; i++) {
        reversed[i] = entries[N - 1 - i];
        names[i] = entries[i].path;
    }
    O2nRomfsImage a, b;
    char error[128];
    assert(o2n_romfs_build(entries, N, &a, error, sizeof(error)) == 0);
    assert(o2n_romfs_build(reversed, N, &b, error, sizeof(error)) == 0);
    assert(a.dir_count == 6 && a.file_count == 7);
    assert(a.meta_size == b.meta_size);
    assert(memcmp(a.header, b.header, sizeof(a.header)) == 0);
    assert(memcmp(a.meta, b.meta, a.meta_size) == 0);
    for (unsigned i = 0; i < N; i++) {
        const O2nRomfsFile *file = o2n_romfs_find_file(&a, names, entries[i].path);
        assert(entries[i].dir ? !file : file && file->size == entries[i].size);
    }
    o2n_romfs_free(&a);
    o2n_romfs_free(&b);

    O2nRomfsEntry collision[] = {{"a", 1, false}, {"a/b", 1, false}};
    assert(o2n_romfs_build(collision, 2, &a, error, sizeof(error)) < 0);
}

static void test_overlay_paths(void)
{
    uint8_t pack[O2N_ROVL_HEADER + O2N_ROVL_ENTRY + 1] = {0};
    O2nRovlEntry entry;
    char err[128];
    memcpy(pack, O2N_ROVL_MAGIC, 8);
    o2n_wr32(pack + 8, 1);
    o2n_wr32(pack + 12, O2N_ROVL_ENTRY);
    uint8_t *e = pack + O2N_ROVL_HEADER;
    /* One byte of file data immediately after the table. */
    e[0x100] = 1;
    e[0x110] = 1;
    e[0x118] = (uint8_t)(sizeof(pack) - 1);
    e[0x119] = (uint8_t)((sizeof(pack) - 1) >> 8);
    const char *paths[] = {"a/b", "", "/a", "a/", "a//b", ".", "..", "a/../b", "a/./b"};
    for (unsigned i = 0; i < sizeof(paths) / sizeof(paths[0]); i++) {
        memset(e, 0, O2N_ROVL_PATH);
        memcpy(e, paths[i], strlen(paths[i]));
        int result = o2n_rovl_parse(pack, sizeof(pack), sizeof(pack), &entry, 1, err, sizeof(err));
        assert(i == 0 ? result == 1 : result < 0);
    }
}

int main(void)
{
    test_overlay_paths();
    test_shuffled_build();
    test_prefix_boundaries();
    test_overlay_lookup();
    O2nRomfsImage img;
    O2nRomfsSpan span;
    char error[128];
    O2nRomfsEntry entries[] = {
        {"folder/a", 3, false}, {"folder/b", 2, false}, {"empty", 0, true}
    };
    assert(o2n_romfs_build(entries, 3, &img, error, sizeof(error)) == 0);
    assert(img.file_count == 2 && img.dir_count == 3);
    const char *names[] = {"folder/a", "folder/b", "empty"};
    const O2nRomfsFile *found = o2n_romfs_find_file(&img, names, "folder/b");
    assert(found && found->entry == 1 && found->size == 2);
    assert(o2n_romfs_find_file(&img, names, "folder/a")->entry == 0);
    assert(!o2n_romfs_find_file(&img, names, "empty"));
    assert(!o2n_romfs_find_file(&img, names, "folder/c"));
    assert(!o2n_romfs_find_file(&img, names, NULL));
    assert(o2n_romfs_span(&img, O2N_ROMFS_PARTITION, 100, &span));
    assert(span.kind == O2N_ROMFS_SPAN_FILE && span.len == 3);
    assert(o2n_romfs_span(&img, O2N_ROMFS_PARTITION + 3, 100, &span));
    assert(span.kind == O2N_ROMFS_SPAN_ZERO && span.len == 13);
    assert(!o2n_romfs_span(&img, img.size, 1, &span));
    for (uint64_t off = 0; off <= img.size; off++) {
        O2nRomfsSpan reference;
        bool valid = o2n_romfs_span(&img, off, 17, &reference);
        for (uint32_t hint = 0; hint < 4; hint++) {
            bool found_hint = o2n_romfs_span_hint(&img, off, 17, hint, &span);
            assert(found_hint == valid);
            if (valid) {
                assert(span.kind == reference.kind && span.len == reference.len);
                assert(span.mem == reference.mem && span.file == reference.file);
                assert(span.file_off == reference.file_off);
            }
        }
    }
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

    /* Consecutive files can share a parent; equal-length parents must
       still be distinguished. Check the actual metadata references. */
    O2nRomfsEntry parents[] = {
        {"bb/z", 1, false}, {"aa/y", 1, false}, {"root", 1, false},
        {"bb/a", 1, false}, {"aa/a", 1, false}
    };
    assert(o2n_romfs_build(parents, 5, &img, error, sizeof(error)) == 0);
    uint32_t dir_at = (uint32_t)(o2n_rd64(img.header + 0x18) - img.meta_offset);
    uint32_t file_at = (uint32_t)(o2n_rd64(img.header + 0x38) - img.meta_offset);
    const char *expected_parent[] = {"aa", "aa", "bb", "bb", ""};
    for (unsigned i = 0; i < 5; i++) {
        const uint8_t *file = img.meta + file_at;
        const uint8_t *dir = img.meta + dir_at + o2n_rd32(file);
        uint32_t len = o2n_rd32(dir + 20);
        assert(len == strlen(expected_parent[i]));
        assert(memcmp(dir + 24, expected_parent[i], len) == 0);
        file_at += 32 + ((o2n_rd32(file + 28) + 3) & ~3u);
    }
    o2n_romfs_free(&img);

    O2nRomfsEntry conflict[] = {{"a/b", 1, false}, {"a", 2, false}};
    assert(o2n_romfs_build(conflict, 2, &img, error, sizeof(error)) < 0);

    O2nRovl ranges[] = {
        {1, 10, 5, 100}, {1, 20, 10, 200}, {3, 0, 4, 300}
    };
    uint64_t pack;
    uint32_t index;
    assert(o2n_rovl_piece(ranges, 3, 0, 0, 20, &pack, &index) == 20);
    assert(pack == UINT64_MAX && index == UINT32_MAX);
    assert(o2n_rovl_piece(ranges, 3, 1, 8, 10, &pack, &index) == 2);
    assert(pack == UINT64_MAX);
    assert(o2n_rovl_piece(ranges, 3, 1, 12, 10, &pack, &index) == 3);
    assert(pack == 102 && index == 0);
    assert(o2n_rovl_piece(ranges, 3, 1, 15, 3, &pack, &index) == 3);
    assert(pack == UINT64_MAX);
    assert(o2n_rovl_piece(ranges, 3, 1, 20, 50, &pack, &index) == 10);
    assert(pack == 200 && index == 1);
    assert(o2n_rovl_piece(ranges, 3, 1, 30, UINT64_MAX, &pack, &index) == UINT64_MAX);
    assert(pack == UINT64_MAX);
    assert(o2n_rovl_piece(ranges, 3, 3, 3, 10, &pack, &index) == 1);
    assert(pack == 303 && index == 2);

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
