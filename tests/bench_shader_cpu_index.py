#!/usr/bin/env python3
"""Compare the runtime's shader CPU index with a linear scan on the host."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PREFIX = r"""
#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>
#include <time.h>
typedef int O2nSpin;
#define O2N_SPIN_INIT 0
static void o2n_spin_lock(O2nSpin *p) { (void)p; }
static void o2n_spin_unlock(O2nSpin *p) { (void)p; }
"""
SUFFIX = r"""
static bool linear(uint64_t cpu, uint32_t ncode, uint64_t same, uint64_t *key) {
    for (uint32_t i = 0; i < (1u << SHADER_CACHE_BITS); i++) {
        const ShaderCacheEnt *e = &g_shader_cache[i];
        if (e->used && e->cpu == cpu && e->ncode == ncode && e->same == same) {
            *key = e->key;
            return true;
        }
    }
    return false;
}
int main(void) {
    for (uint32_t i = 1; i <= 30000; i++) {
        uint64_t key = i;
        shader_cache((uint64_t)i * 4096, 64, i, &key, 1, (uint64_t)i * 256, i % 3, NULL);
    }
    uint64_t checks[2] = {0, 0};
    for (int mode = 0; mode < 2; mode++) {
        struct timespec a, b;
        clock_gettime(CLOCK_MONOTONIC, &a);
        for (uint32_t i = 1; i <= 10000; i++) {
            uint32_t v = (i * 7919u) % 30000 + 1;
            uint64_t key = 0;
            if (mode) shader_cache_by_cpu((uint64_t)v * 256, 64, v % 3, &key);
            else linear((uint64_t)v * 256, 64, v % 3, &key);
            checks[mode] += key;
        }
        clock_gettime(CLOCK_MONOTONIC, &b);
        printf("%s %.3f ms checksum %llu\n", mode ? "indexed" : "linear",
               (b.tv_sec - a.tv_sec) * 1000.0 + (b.tv_nsec - a.tv_nsec) / 1e6,
               (unsigned long long)checks[mode]);
    }
    return checks[0] != checks[1];
}
"""


def main():
    source = (ROOT / "src/runtime/nvn.c").read_text(encoding="utf-8")
    start = source.index("#define SHADER_CACHE_BITS")
    end = source.index("/* The first 8 bytes of SHA-256", start)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        (path / "bench.c").write_text(PREFIX + source[start:end] + SUFFIX, encoding="utf-8")
        subprocess.run(["cc", "-O2", str(path / "bench.c"), "-o", str(path / "bench")],
                       check=True)
        subprocess.run([str(path / "bench")], check=True)


if __name__ == "__main__":
    main()
