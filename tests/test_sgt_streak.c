/* Over-budget and under-budget streaks must each be consecutive. */
#include "o2n/pgate.h"

#include <assert.h>

static void test_streak_reference(void)
{
    O2nSgtCount c = {0};
    unsigned over = 0, under = 0;
    bool shrunk = false;
    uint32_t seed = 0x12345678;
    for (unsigned i = 0; i < 100000; i++) {
        seed = seed * 1664525u + 1013904223u;
        uint64_t ns = (seed >> 16) % 120;
        int expected = -1;
        if (ns > 100) {
            under = 0;
            if (++over == 3) {
                over = 0;
                shrunk = true;
                expected = 0;
            }
        } else if (ns < 80) {
            over = 0;
            if (++under == 2) {
                under = 0;
                if (shrunk) {
                    expected = 1;
                }
            }
        } else {
            over = under = 0;
        }
        assert(o2n_sgt_step(&c, ns, 100, 80, 3, 2) == expected);
        assert(c.shrunk == shrunk);
    }
}

int main(void)
{
    test_streak_reference();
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
