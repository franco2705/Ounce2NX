"""Test the runtime shader CPU index against a linear scan on the host."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ShaderCpuIndexTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("cc"), "requires a C compiler")
    def test_index_matches_cache_after_updates(self):
        source = (ROOT / "src/runtime/nvn.c").read_text(encoding="utf-8")
        start = source.index("#define SHADER_CACHE_BITS")
        end = source.index("/* The first 8 bytes of SHA-256", start)
        harness = """
#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>
#include <assert.h>
typedef int O2nSpin;
#define O2N_SPIN_INIT 0
static void o2n_spin_lock(O2nSpin *p) { (void)p; }
static void o2n_spin_unlock(O2nSpin *p) { (void)p; }
"""
        harness += source[start:end]
        harness += """
static bool reference(uint64_t cpu, uint32_t ncode, uint64_t same, uint64_t *key) {
    if (!cpu) return false;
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
    for (uint32_t i = 1; i <= 4000; i++) {
        uint64_t key = i * 17ull;
        assert(shader_cache(i * 4096ull, 64, i, &key, 1,
                            (i % 500 + 1) * 16ull, i % 3, NULL));
    }
    for (uint32_t i = 1; i <= 1500; i++) {
        uint64_t key = i * 23ull;
        /* Move some existing entries between buckets, including to zero. */
        uint64_t cpu = i % 7 ? (i % 600 + 1) * 16ull : 0;
        assert(shader_cache(i * 4096ull, 64, i, &key, 1, cpu, i % 3, NULL));
        uint64_t a = 0, b = 0;
        bool x = shader_cache_by_cpu(cpu, 64, i % 3, &a);
        bool y = reference(cpu, 64, i % 3, &b);
        assert(x == y && (!x || a == b));
    }
    return 0;
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "index.c").write_text(harness, encoding="utf-8")
            subprocess.run(["cc", "-std=gnu11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-Wno-unused-function", str(path / "index.c"),
                            "-o", str(path / "index")], check=True)
            subprocess.run([str(path / "index")], check=True)


if __name__ == "__main__":
    unittest.main()
