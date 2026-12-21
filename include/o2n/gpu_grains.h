#pragma once

#include <stdbool.h>
#include <stdint.h>

/* Conservative GPU address filter. Bits are never cleared while the filter
   is in use, so collisions can only cause an extra lookup. */
#define O2N_GPU_GRAIN_SHIFT 21u
#define O2N_GPU_GRAIN_WORDS 32u
#define O2N_GPU_GRAIN_LIMIT 64u

typedef struct {
    uint64_t words[O2N_GPU_GRAIN_WORDS];
} O2nGpuGrains;

/* Once a bit is set, avoid an atomic read-modify-write on every texture
   in the same grain. Acquire pairs with the first writer's release. */
static inline void o2n_gpu_grains_mark(O2nGpuGrains *g, unsigned word, uint64_t mask)
{
    if ((__atomic_load_n(&g->words[word], __ATOMIC_ACQUIRE) & mask) != mask) {
        __atomic_fetch_or(&g->words[word], mask, __ATOMIC_RELEASE);
    }
}

static inline void o2n_gpu_grains_note(O2nGpuGrains *g, uint64_t addr, uint64_t size)
{
    if (!size) return;
    if (size - 1 > UINT64_MAX - addr) {
        for (unsigned i = 0; i < O2N_GPU_GRAIN_WORDS; i++) {
            o2n_gpu_grains_mark(g, i, UINT64_MAX);
        }
        return;
    }
    uint64_t first = addr >> O2N_GPU_GRAIN_SHIFT;
    uint64_t last = (addr + size - 1) >> O2N_GPU_GRAIN_SHIFT;
    /* Large ranges are uncommon. Mark the entire filter if needed. */
    if (last - first >= O2N_GPU_GRAIN_WORDS * 64u - 1u) {
        for (unsigned i = 0; i < O2N_GPU_GRAIN_WORDS; i++) {
            o2n_gpu_grains_mark(g, i, UINT64_MAX);
        }
        return;
    }
    for (uint64_t i = first; i <= last; i++) {
        unsigned bit = (unsigned)(i % (O2N_GPU_GRAIN_WORDS * 64u));
        o2n_gpu_grains_mark(g, bit >> 6, UINT64_C(1) << (bit & 63u));
    }
}

static inline bool o2n_gpu_grains_maybe(const O2nGpuGrains *g, uint64_t addr, uint64_t size)
{
    if (!size) return false;
    if (size - 1 > UINT64_MAX - addr) return true;
    uint64_t first = addr >> O2N_GPU_GRAIN_SHIFT;
    uint64_t last = (addr + size - 1) >> O2N_GPU_GRAIN_SHIFT;
    if (last - first >= O2N_GPU_GRAIN_LIMIT) return true;
    for (uint64_t i = first; i <= last; i++) {
        unsigned bit = (unsigned)(i % (O2N_GPU_GRAIN_WORDS * 64u));
        if ((__atomic_load_n(&g->words[bit >> 6], __ATOMIC_ACQUIRE) >> (bit & 63u)) & 1u) return true;
    }
    return false;
}
