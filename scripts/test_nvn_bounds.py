#!/usr/bin/env python3
"""Exercise production NVN address bounds and DLSS rounding on the host."""
import os
from pathlib import Path
import subprocess
import tempfile

source = (Path(__file__).resolve().parents[1] / "src/runtime/nvn.c").read_text()


def function(signature):
    start = source.index(signature)
    opening = source.index("{", start)
    depth = 1
    end = opening + 1
    while depth:
        if end >= len(source):
            raise ValueError(f"Unterminated function: {signature}")
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end]


program = r"""
#include <assert.h>
#include <stdint.h>
#include <stddef.h>
#include <stdbool.h>
#include <limits.h>
typedef struct { uint32_t width, height; } NvnTex;
typedef struct { int32_t x, y, z, width, height, depth; } NvnCopyRegion;
typedef struct {
    int used, state;
    uint64_t gpu, size;
    uint8_t *cpu;
} NvnPoolHost;
static struct { NvnPoolHost pools[1]; } g_nvn;
static int slot;
static int o2n_nvn_gpu_pool(uint64_t gpu) { (void)gpu; return slot; }
static uint32_t nvn_pools_top(void) { return 1; }
""" + function("const uint8_t *o2n_nvn_gpu_to_cpu(") + "\n" + function("static int32_t dlss_div(") + "\n" + function("static bool dlss_rect(") + r"""
int main(void) {
    uint8_t bytes[16] = {0};
    g_nvn.pools[0] = (NvnPoolHost){1, 1, 1024, sizeof(bytes), bytes};
    slot = 1;
    assert(o2n_nvn_gpu_to_cpu(1024, 16) == bytes);
    assert(o2n_nvn_gpu_to_cpu(1039, 1) == bytes + 15);
    assert(o2n_nvn_gpu_to_cpu(1040, 0) == bytes + 16);
    assert(!o2n_nvn_gpu_to_cpu(1040, 1));
    assert(!o2n_nvn_gpu_to_cpu(1041, 0));
    assert(!o2n_nvn_gpu_to_cpu(1023, 1));
    assert(!o2n_nvn_gpu_to_cpu(1025, UINT64_MAX));
    assert(!o2n_nvn_gpu_to_cpu(UINT64_MAX, 2));
    slot = 0;
    assert(!o2n_nvn_gpu_to_cpu(1024, 1));
    slot = -1;
    assert(o2n_nvn_gpu_to_cpu(1024, 1) == bytes);
    g_nvn.pools[0].state = 0;
    assert(!o2n_nvn_gpu_to_cpu(1024, 1));
    NvnTex tex = {1920, 1080};
    NvnCopyRegion rect;
    assert(dlss_rect(&tex, 100, 200, INT32_MAX, INT32_MAX, &rect));
    assert(rect.x == 100 && rect.y == 200 && rect.width == 1820 && rect.height == 880);
    assert(dlss_rect(&tex, -1, -2, 0, 0, &rect));
    assert(rect.x == 0 && rect.y == 0 && rect.width == 1920 && rect.height == 1080);
    assert(!dlss_rect(&tex, 1920, 0, 1, 1, &rect));
    assert(!dlss_rect(&tex, INT32_MAX, INT32_MAX, INT32_MAX, INT32_MAX, &rect));
    tex = (NvnTex){UINT32_MAX, UINT32_MAX};
    assert(dlss_rect(&tex, 0, 0, 0, 0, &rect));
    assert(rect.width == INT32_MAX && rect.height == INT32_MAX);
    for (int32_t d = 1; d <= 3; ++d) {
        for (int32_t v = -1; v < 100; ++v)
            assert(dlss_div(v, d) == (v > 0 ? (v + d - 1) / d : 0));
        assert(dlss_div(INT32_MAX, d) == ((int64_t)INT32_MAX + d - 1) / d);
        assert(dlss_div(INT32_MAX - 1, d) == ((int64_t)INT32_MAX + d - 2) / d);
    }
    return 0;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    (root / "test.c").write_text(program)
    subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-O2", "-Wall", "-Wextra",
                    "-Werror", "-fsanitize=undefined", "-fno-sanitize-recover=all",
                    str(root / "test.c"), "-o", str(root / "test")], check=True)
    subprocess.run([str(root / "test")], check=True)
print("NVN bounds and rounding checks passed")
