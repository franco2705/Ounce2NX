#include "o2n/nvn_vmap.h"

#include <assert.h>
#include <stddef.h>

int main(void)
{
    const uint8_t kinds[] = {1, 1, 0, 7, 7};
    assert(o2n_vmap_kind_matches(kinds, 0, 2, 1));
    assert(o2n_vmap_kind_matches(kinds, 3, 5, 7));
    assert(!o2n_vmap_kind_matches(kinds, 1, 4, 1));
    assert(!o2n_vmap_kind_matches(kinds, 2, 3, 0));
    assert(!o2n_vmap_kind_matches(kinds, 0, 0, 1));
    assert(!o2n_vmap_kind_matches(NULL, 0, 1, 1));
    return 0;
}
