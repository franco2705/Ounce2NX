#pragma once

#include <stdint.h>

/* FNV-1a of a normalized 0x48-byte shader control header. */
static inline uint64_t o2n_ctl_hash(const uint8_t head[0x48])
{
    uint64_t h = UINT64_C(0xcbf29ce484222325);
    for (unsigned i = 0; i < 0x48; i++) {
        h = (h ^ head[i]) * UINT64_C(0x100000001b3);
    }
    return h;
}

/* The same hash with the variant ID at 0x20..0x2f zeroed. Used only
   when a shader is absent from the primary cache. */
static inline uint64_t o2n_ctl_idless(const uint8_t head[0x48])
{
    const uint64_t prime = UINT64_C(0x100000001b3);
    uint64_t h = UINT64_C(0xcbf29ce484222325);
    for (unsigned i = 0; i < 0x20; i++) {
        h = (h ^ head[i]) * prime;
    }
    /* Sixteen zero bytes multiply the prefix by prime^16 modulo 2^64. */
    h *= UINT64_C(0x4efe15c813151841);
    for (unsigned i = 0x30; i < 0x48; i++) {
        h = (h ^ head[i]) * prime;
    }
    return h;
}
