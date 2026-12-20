/* Host-only tests for the same NSO parser and loader used on Switch. */
#include "o2n/nso.h"
#include "o2n/codec.h"
#include "o2n/util.h"

#include <assert.h>
#include <string.h>

static void test_lz4_short_offsets(void)
{
    for (unsigned off = 1; off < 8; off++) {
        for (unsigned len = 4; len <= 18; len++) {
            uint8_t src[16] = {0};
            uint8_t dst[64], expected[32];
            src[0] = (uint8_t)((off << 4) | (len - 4));
            for (unsigned i = 0; i < off; i++) {
                src[1 + i] = expected[i] = (uint8_t)('a' + i);
            }
            src[1 + off] = (uint8_t)off;
            for (unsigned i = 0; i < len; i++) {
                expected[off + i] = expected[i];
            }
            memset(dst, 0xa5, sizeof(dst));
            size_t size = off + len;
            assert(o2n_lz4_decompress(src, off + 3, dst, size) == (long)size);
            assert(memcmp(dst, expected, size) == 0 && dst[size] == 0xa5);
            memset(dst, 0xa5, sizeof(dst));
            assert(o2n_lz4_decompress(src, off + 3, dst, sizeof(dst)) == (long)size);
            assert(memcmp(dst, expected, size) == 0);
        }
    }
}

int main(void)
{
    test_lz4_short_offsets();
    uint8_t file[0x104] = {0};
    uint8_t image[0x4000] = {0};
    O2nNsoHeader header;
    char error[128];
    memcpy(file, "NSO0", 4);
    o2n_wr32(file + 0x10, 0x100);
    o2n_wr32(file + 0x18, 4);
    o2n_wr32(file + 0x60, 4);
    o2n_wr32(file + 0x24, 0x1000);
    o2n_wr32(file + 0x34, 0x2000);
    memcpy(file + 0x100, "test", 4);

    assert(o2n_nso_parse(file, sizeof(file), sizeof(file), &header, error, sizeof(error)) == 0);
    assert(o2n_nso_image_size(&header) == 0x2000);
    assert(o2n_nso_load(&header, file, sizeof(file), image, sizeof(image), error, sizeof(error)) == 0);
    assert(memcmp(image, "test", 4) == 0);
    assert(o2n_nso_load(&header, file, sizeof(file) - 1, image, sizeof(image), error, sizeof(error)) < 0);
    assert(o2n_nso_parse(file, 0xff, sizeof(file), &header, error, sizeof(error)) < 0);
    assert(o2n_nso_parse(file, sizeof(file), 0xff, &header, error, sizeof(error)) < 0);
    o2n_wr32(file + 0x10, 0x80);
    assert(o2n_nso_parse(file, sizeof(file), sizeof(file), &header, error, sizeof(error)) < 0);
    o2n_wr32(file + 0x10, 0x100);
    o2n_wr32(file + 0xC, 0x80);
    assert(o2n_nso_parse(file, sizeof(file), sizeof(file), &header, error, sizeof(error)) < 0);
    o2n_wr32(file + 0xC, 0);
    o2n_wr32(file + 0x24, 1);
    assert(o2n_nso_parse(file, sizeof(file), sizeof(file), &header, error, sizeof(error)) < 0);
}
