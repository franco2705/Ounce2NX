#include "o2n/gpu_grains.h"

#include <assert.h>

int main(void)
{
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
