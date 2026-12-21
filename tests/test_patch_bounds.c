#include "o2n/patch.h"

#include <assert.h>
#include <stdint.h>
#include <string.h>

void o2n_log(int level, const char *fmt, ...)
{
    (void)level;
    (void)fmt;
}

static uint64_t near_end_text(void *ctx, const char *module, uint32_t *size)
{
    (void)ctx;
    *size = 16;
    return strcmp(module, "main") == 0 ? UINT64_MAX - 3 : 4;
}

int main(void)
{
    O2nPatch patch;
    assert(o2n_patch_parse("cave+0x3ffc 0x0 0x1", &patch));
    assert(!o2n_patch_parse("cave+0x4000 0x0 0x1", &patch));
    assert(!o2n_patch_parse("main+0x0 0x0 b:cave+0xfffffffc", &patch));
    assert(o2n_patch_parse("main+0xfffffffc 0x0 0x1", &patch));
    char branch_error[160];
    assert(o2n_patch_parse("main+0x4 0x0 b:other+0x0", &patch));
    assert(o2n_patch_branches(&patch, 1, near_end_text, NULL,
                              branch_error, sizeof(branch_error)) < 0);
    assert(o2n_patch_parse("other+0x0 0x0 b:main+0x4", &patch));
    assert(o2n_patch_branches(&patch, 1, near_end_text, NULL,
                              branch_error, sizeof(branch_error)) < 0);
    uint32_t word;
    assert(o2n_patch_branch(0x8000000, 0, false, &word) && word == 0x16000000);
    assert(o2n_patch_branch(0, 0x7fffffc, true, &word) && word == 0x95ffffff);
    assert(!o2n_patch_branch(0, 0x8000000, false, &word));
    assert(!o2n_patch_branch(0x8000004, 0, false, &word));
    assert(!o2n_patch_branch(0, UINT64_MAX - 3, false, &word));
    assert(!o2n_patch_branch(3, 4, false, &word));
    uint32_t image[4] = {1, 2, 3, 4};
    O2nPatch patches[2] = {0};
    bool applied[2] = {false, false};
    char error[160];
    assert(o2n_patch_parse("main+0x0 0x1 0x9", &patches[0]));
    assert(o2n_patch_parse("main+0x8 0x3 0xa", &patches[1]));
    assert(o2n_patch_apply((uint8_t *)image, 4, 12, 4, "main", patches, 2,
                           applied, error, sizeof(error)) < 0);
    assert(image[0] == 1 && image[2] == 3 && !applied[0] && !applied[1]);
    assert(o2n_patch_apply((uint8_t *)image, 4, 8, 4, "main", patches, 2,
                           applied, error, sizeof(error)) == 2);
    assert(image[0] == 9 && image[2] == 10 && applied[0] && applied[1]);
    assert(o2n_patch_parse("main+0x4 0x2 0xb", &patches[0]));
    assert(o2n_patch_apply((uint8_t *)image, 0, SIZE_MAX - 3, 8, "main", patches, 1,
                           applied, error, sizeof(error)) < 0);
    return 0;
}
