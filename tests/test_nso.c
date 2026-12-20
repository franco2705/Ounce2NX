/* Host-only tests for the same NSO parser and loader used on Switch. */
#include "o2n/nso.h"
#include "o2n/util.h"

#include <assert.h>
#include <string.h>

int main(void)
{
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
