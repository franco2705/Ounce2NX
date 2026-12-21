#include "o2n/nvn_vmap.h"

#include <assert.h>
#include <stddef.h>
#include <string.h>

int main(void)
{
    const uint8_t kinds[] = {1, 1, 0, 7, 7};
    assert(o2n_vmap_kind_matches(kinds, 0, 2, 1));
    assert(o2n_vmap_kind_matches(kinds, 3, 5, 7));
    assert(!o2n_vmap_kind_matches(kinds, 1, 4, 1));
    assert(!o2n_vmap_kind_matches(kinds, 2, 3, 0));
    assert(!o2n_vmap_kind_matches(kinds, 0, 0, 1));
    assert(!o2n_vmap_kind_matches(NULL, 0, 1, 1));
    uint8_t data[80];
    memset(data, 17, sizeof(data));
    for (size_t first = 0; first < sizeof(data); first++) {
        for (size_t end = first + 1; end <= sizeof(data); end++) {
            assert(o2n_vmap_kind_matches(data, first, end, 17));
            for (size_t at = first; at < end; at++) {
                data[at] = 18;
                assert(!o2n_vmap_kind_matches(data, first, end, 17));
                data[at] = 17;
            }
        }
    }
    return 0;
}
