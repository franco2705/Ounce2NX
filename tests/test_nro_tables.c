#include "o2n/nro.h"

#include <assert.h>
#include <stdint.h>
#include <string.h>

static unsigned char image[0x3000];

static void wr32(size_t at, uint32_t v)
{
    for (unsigned i = 0; i < 4; i++) image[at + i] = (unsigned char)(v >> (8 * i));
}

static void wr64(size_t at, uint64_t v)
{
    for (unsigned i = 0; i < 8; i++) image[at + i] = (unsigned char)(v >> (8 * i));
}

static void entry(size_t at, uint64_t tag, uint64_t value)
{
    wr64(at, tag);
    wr64(at + 8, value);
}

int main(void)
{
    O2nNro out;
    wr32(4, 0x100);
    memcpy(image + 0x10, "NRO0", 4);
    wr32(0x18, sizeof(image));
    for (unsigned i = 0; i < 3; i++) {
        wr32(0x20 + 8 * i, 0x1000 * i);
        wr32(0x24 + 8 * i, 0x1000);
    }
    memcpy(image + 0x100, "MOD0", 4);
    wr32(0x104, 0x80);
    entry(0x180, 4, 0x1000);
    wr32(0x1004, 1);
    entry(0x190, 6, 0x1100);
    entry(0x1a0, 5, 0x1200);
    entry(0x1b0, 10, 16);
    assert(o2n_nro_parse(image, sizeof(image), 0, &out, NULL, 0) == 0);
    assert(out.hdr.dynsym_size == 24 && out.hdr.dynstr_size == 16);

    entry(0x180, 4, UINT64_MAX - 3);
    entry(0x190, 6, UINT64_MAX - 31);
    entry(0x1a0, 5, UINT64_MAX - 7);
    assert(o2n_nro_parse(image, sizeof(image), 0, &out, NULL, 0) == 0);
    assert(out.hdr.dynsym_size == 0 && out.hdr.dynstr_size == 0);

    entry(0x180, 4, 0x1000);
    entry(0x190, 6, 0x1100);
    entry(0x1a0, 5, 0x1200);
    entry(0x1b0, 10, UINT64_MAX);
    assert(o2n_nro_parse(image, sizeof(image), 0, &out, NULL, 0) == 0);
    assert(out.hdr.dynsym_size == 0 && out.hdr.dynstr_size == 0);
    entry(0x180, 4, 0x1000);
    entry(0x190, 6, 0x1100);
    entry(0x1a0, 5, 0x1200);
    entry(0x1b0, 10, 16);
    for (size_t at = 0x1c0; at < sizeof(image); at += 16) {
        entry(at, 1, 0);
    }
    assert(o2n_nro_parse(image, sizeof(image), 0, &out, NULL, 0) == 0);
    assert(out.hdr.dynsym_size == 0 && out.hdr.dynstr_size == 0);
    return 0;
}
