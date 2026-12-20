/* Exercise sorted insertion, lookup and compaction of native spans. */
#include "o2n/spanset.h"

#include <assert.h>
#include <pthread.h>
#include <string.h>

static O2nSpanSet shared;

static void *update_spans(void *arg)
{
    (void)arg;
    for (unsigned round = 0; round < 10000; round++) {
        for (unsigned i = 0; i < 32; i++) {
            assert(o2n_spanset_add(&shared, 16u * i, 16u * i + 8, 1, i));
        }
        assert(o2n_spanset_drop(&shared, 1) == 32);
    }
    return NULL;
}

static void *read_spans(void *arg)
{
    uintptr_t start = (uintptr_t)arg;
    for (unsigned i = 0; i < 500000; i++) {
        uint32_t index = (uint32_t)(i + start) % 32;
        uint64_t addr = 16u * index + 3;
        O2nSpan span;
        int found = o2n_spanset_find_span(&shared, addr, &span);
        if (found == 1) {
            assert(span.lo == 16u * index && span.hi == span.lo + 8);
            assert(span.tag == 1 && span.aux == index);
        } else {
            assert(found == 0 || found == -1);
        }
    }
    return NULL;
}

static void test_concurrent(void)
{
    pthread_t writer, readers[3];
    assert(pthread_create(&writer, NULL, update_spans, NULL) == 0);
    for (uintptr_t i = 0; i < 3; i++) {
        assert(pthread_create(&readers[i], NULL, read_spans, (void *)i) == 0);
    }
    assert(pthread_join(writer, NULL) == 0);
    for (unsigned i = 0; i < 3; i++) assert(pthread_join(readers[i], NULL) == 0);
}

int main(void)
{
    test_concurrent();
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
