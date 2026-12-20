#pragma once

#include <stdint.h>

/* FNV-1a of a normalized 0x48-byte shader control header, with and without
   its 16-byte variant ID at 0x20. The caller zeroes bytes 0x30..0x33. */
static inline void o2n_ctl_hashes(const uint8_t head[0x48], uint64_t *hash, uint64_t *idless)
{
    const uint64_t prime = UINT64_C(0x100000001b3);
    uint64_t h = UINT64_C(0xcbf29ce484222325);
    for (unsigned i = 0; i < 0x20; i++) {
        h = (h ^ head[i]) * prime;
    }
    /* Sixteen zero bytes multiply the prefix by prime^16 modulo 2^64. */
    uint64_t same = h * UINT64_C(0x4efe15c813151841);
    for (unsigned i = 0x20; i < 0x30; i++) {
        h = (h ^ head[i]) * prime;
    }
    for (unsigned i = 0x30; i < 0x48; i++) {
        h = (h ^ head[i]) * prime;
        same = (same ^ head[i]) * prime;
    }
    *hash = h;
    *idless = same;
}
