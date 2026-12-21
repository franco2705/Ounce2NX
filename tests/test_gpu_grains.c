#include "o2n/gpu_grains.h"

#include <assert.h>

/* Every actual overlap must survive the conservative filter, including
   wraparound of the filter's grain indices. */
static void test_overlapping_ranges(void)
{
    const uint64_t grain = UINT64_C(1) << O2N_GPU_GRAIN_SHIFT;
    const uint64_t period = grain * O2N_GPU_GRAIN_WORDS * 64u;
    const uint64_t starts[] = {
        0, grain - 1, grain, grain * 63u - 1,
        period - 1, period, period + grain - 1,
        UINT64_MAX - grain
    };
    const uint64_t sizes[] = {1, 2, 63, grain, grain + 1};
    for (unsigned a = 0; a < sizeof(starts) / sizeof(starts[0]); ++a) {
        for (unsigned b = 0; b < sizeof(sizes) / sizeof(sizes[0]); ++b) {
            O2nGpuGrains filter = {0};
            uint64_t start = starts[a];
            uint64_t size = sizes[b];
            o2n_gpu_grains_note(&filter, start, size);
            for (uint64_t offset = 0; offset < size; offset += size / 7u + 1u) {
                uint64_t point = start + offset;
                assert(o2n_gpu_grains_maybe(&filter, point, 1));
                if (point) assert(o2n_gpu_grains_maybe(&filter, point - 1, 2));
            }
            assert(o2n_gpu_grains_maybe(&filter, start + size - 1, 1));
        }
    }
}

int main(void)
{
    test_overlapping_ranges();
    O2nGpuGrains g = {0};
    uint64_t grain = UINT64_C(1) << O2N_GPU_GRAIN_SHIFT;
    assert(!o2n_gpu_grains_maybe(&g, 0, 1));
    o2n_gpu_grains_note(&g, grain - 3, 8);
    assert(o2n_gpu_grains_maybe(&g, grain - 3, 1));
    assert(o2n_gpu_grains_maybe(&g, grain, 1));
    assert(!o2n_gpu_grains_maybe(&g, 3 * grain, 1));
    assert(!o2n_gpu_grains_maybe(&g, grain, 0));
    assert(o2n_gpu_grains_maybe(&g, UINT64_MAX, 2));
    for (uint64_t i = 0; i < 3000; i++) {
        uint64_t addr = i * 1234567;
        o2n_gpu_grains_note(&g, addr, 123456);
        assert(o2n_gpu_grains_maybe(&g, addr, 123456));
    }
    O2nGpuGrains overflow = {0};
    o2n_gpu_grains_note(&overflow, UINT64_MAX, 2);
    assert(o2n_gpu_grains_maybe(&overflow, 0, 1));
    return 0;
}
