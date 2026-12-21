/* Over-budget and under-budget streaks must each be consecutive. */
#include "o2n/pgate.h"

#include <assert.h>

int main(void)
{
    O2nSgtCount c = {0};
    assert(o2n_sgt_step(&c, 101, 100, 80, 3, 2) == -1);
    assert(o2n_sgt_step(&c, 101, 100, 80, 3, 2) == -1);
    assert(o2n_sgt_step(&c, 70, 100, 80, 3, 2) == -1 && c.count == 1);
    assert(o2n_sgt_step(&c, 101, 100, 80, 3, 2) == -1 && c.count == -1);
    assert(o2n_sgt_step(&c, 101, 100, 80, 3, 2) == -1);
    assert(o2n_sgt_step(&c, 101, 100, 80, 3, 2) == 0);
    assert(o2n_sgt_step(&c, 70, 100, 80, 3, 2) == -1);
    assert(o2n_sgt_step(&c, 70, 100, 80, 3, 2) == 1);
}
