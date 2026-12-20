/* Host-only tests for the same NSO parser and loader used on Switch. */
#include "o2n/nso.h"
#include "o2n/codec.h"
#include "o2n/util.h"

#include <assert.h>
#include <string.h>
#include <stdlib.h>

static void test_sha256(void)
{
    static const uint8_t abc_digest[32] = {
        0xba, 0x78, 0x16, 0xbf, 0x8f, 0x01, 0xcf, 0xea,
        0x41, 0x41, 0x40, 0xde, 0x5d, 0xae, 0x22, 0x23,
        0xb0, 0x03, 0x61, 0xa3, 0x96, 0x17, 0x7a, 0x9c,
        0xb4, 0x10, 0xff, 0x61, 0xf2, 0x00, 0x15, 0xad
    };
    uint8_t digest[32], expected[32], data[256];
    o2n_sha256("abc", 3, digest);
    assert(memcmp(digest, abc_digest, sizeof(digest)) == 0);
    for (unsigned i = 0; i < sizeof(data); i++) data[i] = (uint8_t)i;
    for (size_t n = 0; n <= sizeof(data); n++) {
        o2n_sha256(data, n, expected);
        for (size_t step = 1; step <= 67; step++) {
            O2nSha256 ctx;
            o2n_sha256_init(&ctx);
            for (size_t at = 0; at < n;) {
                size_t take = n - at < step ? n - at : step;
                o2n_sha256_update(&ctx, data + at, take);
                at += take;
            }
            o2n_sha256_final(&ctx, digest);
            assert(memcmp(digest, expected, sizeof(digest)) == 0);
        }
    }
}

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

/* Exercise malformed sequences with exact input allocations and output
   guards. Sanitized builds also check accesses beyond the allocations. */
static void test_lz4_malformed_inputs(void)
{
    uint32_t state = 0x73c91a5u;
    for (unsigned trial = 0; trial < 5000; trial++) {
        state = state * 1664525u + 1013904223u;
        size_t n = 1 + ((state >> 16) % 64);
        state = state * 1664525u + 1013904223u;
        size_t cap = (state >> 16) % 128;
        uint8_t *src = malloc(n), *dst = malloc(cap + 1);
        assert(src && dst);
        for (size_t i = 0; i < n; i++) {
            state = state * 1664525u + 1013904223u;
            src[i] = (uint8_t)(state >> 24);
        }
        memset(dst, 0xa5, cap + 1);
        long result = o2n_lz4_decompress(src, n, dst, cap);
        assert(result < 0 || (size_t)result <= cap);
        assert(dst[cap] == 0xa5);
        free(dst);
        free(src);
    }
}

static void test_lz4_compress_capacity(void)
{
    static uint8_t src[O2N_LZ4_MAX_IN], packed[O2N_LZ4_MAX_IN + 512];
    static uint8_t exact[O2N_LZ4_MAX_IN + 512], decoded[O2N_LZ4_MAX_IN];
    static uint16_t table[1 << O2N_LZ4_HASH_LOG];
    const size_t sizes[] = {0, 1, 14, 15, 16, 269, 270, 4096, O2N_LZ4_MAX_IN};
    uint32_t random = 123456789;
    for (unsigned pattern = 0; pattern < 2; pattern++) {
        for (size_t i = 0; i < sizeof(src); i++) {
            random = random * 1664525u + 1013904223u;
            src[i] = pattern ? (uint8_t)(i % 7) : (uint8_t)(random >> 24);
        }
        for (size_t i = 0; i < sizeof(sizes) / sizeof(sizes[0]); i++) {
            size_t n = sizes[i];
            size_t size = o2n_lz4_compress(src, n, packed, sizeof(packed), table);
            assert(size > 0);
            assert(o2n_lz4_compress(src, n, exact, size, table) == size);
            assert(memcmp(packed, exact, size) == 0);
            assert(o2n_lz4_compress(src, n, exact, size - 1, table) == 0);
            assert(o2n_lz4_decompress(packed, size, decoded, n) == (long)n);
            assert(memcmp(src, decoded, n) == 0);
        }
    }
}

int main(void)
{
    test_sha256();
    test_lz4_short_offsets();
    test_lz4_malformed_inputs();
    test_lz4_compress_capacity();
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
