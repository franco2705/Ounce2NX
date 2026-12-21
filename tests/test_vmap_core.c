#include "o2n/nvn_vmap.h"

#include <assert.h>
#include <stdint.h>
#include <string.h>

int main(void)
{
    assert(o2n_vmap_check(0, O2N_VMAP_PAGE, O2N_VMAP_PAGE, true, 0,
                          O2N_VMAP_PAGE) == O2N_VMAP_OK);
    assert(o2n_vmap_check(-1, 1, 10, false, 0, 0) == O2N_VMAP_RANGE);
    assert(o2n_vmap_check(1, 1, 10, false, 0, 0) == O2N_VMAP_ALIGN);
    assert(o2n_vmap_check(0, UINT64_MAX, 10, false, 0, 0) == O2N_VMAP_RANGE);
    assert(o2n_vmap_check(0, O2N_VMAP_PAGE, O2N_VMAP_PAGE, true, -1,
                          O2N_VMAP_PAGE) == O2N_VMAP_RANGE);

    O2nVmapRun run = {100, 100, 500, 3, 7}, out[2];
    assert(!o2n_vmap_overlaps(&run, 0, 100));
    assert(!o2n_vmap_overlaps(&run, 200, 300));
    assert(o2n_vmap_cut(&run, 125, 175, out) == 2);
    assert(out[0].voff == 100 && out[0].size == 25 && out[0].poff == 500);
    assert(out[1].voff == 175 && out[1].size == 25 && out[1].poff == 575);
    assert(out[1].pslot == 3 && out[1].kind == 7);
    assert(o2n_vmap_cut(&run, 0, 300, out) == 0);
    assert(o2n_vmap_cut(&run, 200, 300, out) == 1 && out[0].size == 100);

    /* A virtual end beyond UINT64_MAX must not wrap in range arithmetic. */
    O2nVmapRun high = {UINT64_MAX - 10, 20, 100, 1, 2};
    assert(o2n_vmap_overlaps(&high, UINT64_MAX - 5, UINT64_MAX));
    assert(o2n_vmap_cut(&high, UINT64_MAX - 5, UINT64_MAX - 2, out) == 2);
    assert(out[0].size == 5 && out[1].size == 12 && out[1].poff == 108);

    uint8_t kinds[4];
    memset(kinds, 1, sizeof(kinds));
    o2n_vmap_note_kinds(kinds, 4, 1, 3 * O2N_VMAP_PAGE + 1, 7);
    assert(kinds[0] == 1 && kinds[1] == 7 && kinds[2] == 7 && kinds[3] == 1);
    o2n_vmap_note_kinds(kinds, 4, O2N_VMAP_PAGE - 1, O2N_VMAP_PAGE + 1, 0);
    assert(kinds[0] == 0 && kinds[1] == 0 && kinds[2] == 7);
    o2n_vmap_note_kinds(kinds, 4, 3 * O2N_VMAP_PAGE, UINT64_MAX, 9);
    assert(kinds[3] == 9);
    o2n_vmap_note_kinds(kinds, 4, UINT64_MAX, 0, 0);
    assert(kinds[3] == 9);

    uint64_t off = 0;
    assert(o2n_cpuaddr_in_pool(105, 5, 100, 10, &off) == O2N_CPUADDR_IN && off == 5);
    assert(o2n_cpuaddr_in_pool(105, 6, 100, 10, &off) == O2N_CPUADDR_CROSS);
    assert(o2n_cpuaddr_in_pool(110, 0, 100, 10, &off) == O2N_CPUADDR_OUT);
    assert(o2n_cpuaddr_in_pool(109, 0, 100, 10, &off) == O2N_CPUADDR_IN);

    assert(o2n_copy_extent(5, 7, 2, 4, 4, 8, 24, 64) == 104);
    assert(o2n_copy_extent(5, 7, 2, 4, 4, 8, 0, 0) == 64);
    assert(o2n_copy_extent(0, 7, 2, 4, 4, 8, 0, 0) == 0);
    assert(o2n_copy_extent(1, 2, 3, 1, 1, 1, INT64_MAX, INT64_MAX) == UINT64_MAX);
    return 0;
}
