/* Exercise sorted insertion, lookup and compaction of native spans. */
#include "o2n/spanset.h"

#include <assert.h>
#include <string.h>

int main(void)
{
    static O2nSpanSet set;
    O2nSpan span;
    for (unsigned i = 100; i-- > 0;) {
        assert(o2n_spanset_add(&set, 10 * i, 10 * i + 5, i % 3, i));
    }
    assert(o2n_spanset_drop(&set, 9) == 0);
    assert(o2n_spanset_drop(&set, 1) == 33);
    assert(o2n_spanset_drop(&set, 1) == 0);
    for (unsigned i = 0; i < 100; i++) {
        int found = o2n_spanset_find_span(&set, 10 * i + 2, &span);
        assert(found == (i % 3 != 1));
        if (found) {
            assert(span.tag == i % 3 && span.aux == i);
        }
        assert(o2n_spanset_find_span(&set, 10 * i + 5, &span) == 0);
    }
    assert(!o2n_spanset_add(&set, 1, 3, 4, 0)); /* overlap disables lookups */
    assert(o2n_spanset_find_span(&set, 2, &span) == -1);
}
