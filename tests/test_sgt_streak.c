/* Over-budget and under-budget streaks must each be consecutive. */
#include "o2n/pgate.h"

#include <assert.h>

int main(void)
{
    O2nRepeat repeat = {0};
    assert(o2n_repeat_age(&repeat, 17, 1) == UINT32_MAX);
    assert(!o2n_repeat_seen(&repeat, 17, 1));
    assert(o2n_repeat_streak(&repeat, 17, 1) == 1);
    assert(!o2n_repeat_seen(&repeat, 17, 1));
    assert(o2n_repeat_streak(&repeat, 17, 1) == 1);
    assert(!o2n_repeat_seen(&repeat, 17, 2));
    assert(o2n_repeat_streak(&repeat, 17, 2) == 2);
    assert(o2n_repeat_age(&repeat, 17, 5) == 3);
    assert(o2n_repeat_age(&repeat, 17, 1) == UINT32_MAX);
    assert(!o2n_repeat_seen(&repeat, 17, 5));
    assert(o2n_repeat_streak(&repeat, 17, 5) == 1);
    /* Exercise collisions and eviction against the actual retained slots. */
    for (uint64_t key = 1; key <= 5000; key++) {
        (void)o2n_repeat_seen(&repeat, key, 6);
    }
    for (uint32_t i = 0; i < O2N_REPEAT_SLOTS; i++) {
        const O2nRepeatEntry *entry = &repeat.e[i];
        if (entry->key) {
            assert(o2n_repeat_streak(&repeat, entry->key, entry->last) == entry->streak);
            assert(o2n_repeat_age(&repeat, entry->key, 10) == 10 - entry->last);
        }
    }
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
