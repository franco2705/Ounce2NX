#include "o2n/ctl_hash.h"

#include <assert.h>
#include <string.h>

static uint64_t reference_hash(const uint8_t *p, unsigned n)
{
    uint64_t h = UINT64_C(0xcbf29ce484222325);
    for (unsigned i = 0; i < n; i++) {
        h = (h ^ p[i]) * UINT64_C(0x100000001b3);
    }
    return h;
}

int main(void)
{
    uint32_t random = 0x12345678u;
    for (unsigned trial = 0; trial < 100000; trial++) {
        uint8_t head[0x48], copy[0x48];
        for (unsigned i = 0; i < sizeof(head); i++) {
            random ^= random << 13;
            random ^= random >> 17;
            random ^= random << 5;
            head[i] = (uint8_t)random;
        }
        memset(head + 0x30, 0, 4);
        memcpy(copy, head, sizeof(copy));
        memset(copy + 0x20, 0, 0x10);
        uint64_t hash, idless;
        hash = o2n_ctl_hash(head);
        idless = o2n_ctl_idless(head);
        assert(hash == reference_hash(head, sizeof(head)));
        assert(idless == reference_hash(copy, sizeof(copy)));
    }
    return 0;
}
