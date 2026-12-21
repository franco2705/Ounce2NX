#include "o2n/patch.h"

#include <assert.h>
#include <stdint.h>

int main(void)
{
    O2nPatch patch;
    assert(o2n_patch_parse("cave+0x3ffc 0x0 0x1", &patch));
    assert(!o2n_patch_parse("cave+0x4000 0x0 0x1", &patch));
    assert(!o2n_patch_parse("main+0x0 0x0 b:cave+0xfffffffc", &patch));
    assert(o2n_patch_parse("main+0xfffffffc 0x0 0x1", &patch));
    uint32_t word;
    assert(o2n_patch_branch(0x8000000, 0, false, &word) && word == 0x16000000);
    assert(o2n_patch_branch(0, 0x7fffffc, true, &word) && word == 0x95ffffff);
    assert(!o2n_patch_branch(0, 0x8000000, false, &word));
    assert(!o2n_patch_branch(0x8000004, 0, false, &word));
    assert(!o2n_patch_branch(0, UINT64_MAX - 3, false, &word));
    assert(!o2n_patch_branch(3, 4, false, &word));
    return 0;
}
