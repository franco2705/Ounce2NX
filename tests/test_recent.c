#include "o2n/recent.h"

#include <assert.h>
#include <pthread.h>
#include <stdint.h>

#define SLOTS 16
#define ITERATIONS 100000
static O2nRecentSlot slots[SLOTS];
static uint32_t next;

static void *writer(void *unused)
{
    (void)unused;
    for (unsigned i = 0; i < ITERATIONS; i++) {
        uint32_t seq = __atomic_add_fetch(&next, 1, __ATOMIC_RELAXED);
        o2n_recent_write(&slots[seq % SLOTS], (uint64_t)seq * 3,
                         (uint64_t)seq * 7, seq ^ 0x12345678u, seq);
    }
    return NULL;
}

static void *reader(void *unused)
{
    (void)unused;
    for (unsigned i = 0; i < ITERATIONS; i++) {
        O2nRecentSlot *slot = &slots[i % SLOTS];
        if (!o2n_recent_try_lock(slot)) continue;
        uint32_t seq = slot->record.seq;
        o2n_recent_unlock(slot);
        O2nRecentRecord r;
        if (seq && o2n_recent_read(slot, seq, &r)) {
            assert(r.addr == (uint64_t)seq * 3);
            assert(r.off == (uint64_t)seq * 7);
            assert(r.size == (seq ^ 0x12345678u));
        }
    }
    return NULL;
}

int main(void)
{
    pthread_t threads[6];
    for (unsigned i = 0; i < 6; i++) {
        assert(pthread_create(&threads[i], NULL, i < 4 ? writer : reader, NULL) == 0);
    }
    for (unsigned i = 0; i < 6; i++) assert(pthread_join(threads[i], NULL) == 0);
    return 0;
}
