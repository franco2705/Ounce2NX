/* Tick comparisons remain correct near the uint64_t limit. */
#include "o2n/starve.h"

#include <assert.h>
#include <stdint.h>

static void check(uint64_t span, uint64_t delta, bool held, bool low)
{
    O2nStarve s;
    O2nStarveThread t = {1, 0, 0, 0};
    o2n_starve_init(&s);
    o2n_starve_look(&s, &t, 1, 0, 0);
    t.cpu = delta;
    o2n_starve_look(&s, &t, 1, span, 0);
    assert((s.held[0] != 0) == held);
    assert(s.low[0] == low);
}

int main(void)
{
    check(4, 3, true, false);
    check(5, 3, false, false);
    check(32, 1, false, false);
    check(33, 1, false, true);
    check(UINT64_MAX - 1, UINT64_MAX / 2, false, false);
    check(UINT64_MAX - 1, UINT64_MAX - 2, true, false);
    check(UINT64_MAX - 1, 1, false, true);
}
