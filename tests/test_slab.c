#include "o2n/slab.h"

#include <assert.h>
#include <stdint.h>

void o2n_spin_yield(void) {}

_Alignas(O2N_SLAB_PAGE) static unsigned char arena[3 * O2N_SLAB_PAGE];
static O2nSlab slab;

int main(void)
{
    assert(o2n_slab_init(&slab, arena, sizeof(arena)));
    assert(!o2n_slab_alloc(&slab, 16, SIZE_MAX));
    assert(!o2n_slab_alloc(&slab, 16, sizeof(arena) + 1));
#if SIZE_MAX > UINT32_MAX
    assert(!o2n_slab_alloc(&slab, 16, ((size_t)1 << 44) + O2N_SLAB_PAGE));
#endif
    assert(!o2n_slab_alloc(&slab, 3, 16));
    assert(slab.used_pages == 0 && slab.in_use == 0);
    void *p = o2n_slab_alloc(&slab, O2N_SLAB_PAGE, sizeof(arena));
    assert(p == arena && o2n_slab_size(&slab, p) == sizeof(arena));
    assert(!o2n_slab_alloc(&slab, 16, 1));
    o2n_slab_free(&slab, p);
    p = o2n_slab_alloc(&slab, 32, 17);
    assert(p && ((uintptr_t)p & 31) == 0 && o2n_slab_size(&slab, p) == 32);
    o2n_slab_free(&slab, p);
    assert(slab.in_use == 0);
    return 0;
}
