#pragma once

#include <stdbool.h>
#include <stdint.h>

/* A nonblocking slot for diagnostic records shared by game and service
   threads. A busy slot is skipped. All record access holds busy. */
typedef struct {
    uint64_t addr, off;
    uint32_t size, seq;
} O2nRecentRecord;

typedef struct {
    O2nRecentRecord record;
    uint8_t busy;
} O2nRecentSlot;

static inline bool o2n_recent_try_lock(O2nRecentSlot *slot)
{
    uint8_t expected = 0;
    return __atomic_compare_exchange_n(&slot->busy, &expected, 1, false,
                                       __ATOMIC_ACQUIRE, __ATOMIC_RELAXED);
}

static inline void o2n_recent_unlock(O2nRecentSlot *slot)
{
    __atomic_store_n(&slot->busy, 0, __ATOMIC_RELEASE);
}

static inline bool o2n_recent_write(O2nRecentSlot *slot, uint64_t addr, uint64_t off,
                                    uint32_t size, uint32_t seq)
{
    if (!o2n_recent_try_lock(slot)) return false;
    slot->record.addr = addr;
    slot->record.off = off;
    slot->record.size = size;
    slot->record.seq = seq;
    o2n_recent_unlock(slot);
    return true;
}

static inline bool o2n_recent_read(O2nRecentSlot *slot, uint32_t seq, O2nRecentRecord *out)
{
    if (!o2n_recent_try_lock(slot)) return false;
    bool match = slot->record.seq == seq;
    if (match) {
        out->addr = slot->record.addr;
        out->off = slot->record.off;
        out->size = slot->record.size;
        out->seq = slot->record.seq;
    }
    o2n_recent_unlock(slot);
    return match;
}
