"""Exercise the portable NVN mapping code against Python integer arithmetic."""
from pathlib import Path
import random
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class CopyExtentTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("cc"), "requires a C compiler")
    def test_extent_with_large_strides(self):
        rng = random.Random(71)
        cases = [(1, 3, 1, 1, 1, 1, 2**63 - 1, 0),
                 (1, 3, 2, 1, 1, 1, 2**63 - 1, 0),
                 (4, 4, 1, 1, 1, 4, 0, 0)]
        for _ in range(500):
            cases.append((rng.randrange(1, 2**31), rng.randrange(1, 2**31),
                          rng.randrange(1, 2**31), rng.randrange(1, 100),
                          rng.randrange(1, 100), rng.randrange(1, 2**32),
                          rng.randrange(0, 2**63), rng.randrange(0, 2**63)))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            # Only declarations are needed to compile the file. The image
            # format functions are discarded and their values are not tested.
            (path / "deko3d.h").write_text("""
enum { DkImageFormat_S8, DkImageFormat_Z16, DkImageFormat_Z24X8,
       DkImageFormat_Z24S8, DkImageFormat_ZF32_X24S8, DkImageFormat_ZF32 };
""")
            (path / "driver.c").write_text("""
#include <assert.h>
#include <inttypes.h>
#include <stdio.h>
#include "o2n/nvn_vmap.h"
int main(void) {
    const uint64_t page = O2N_VMAP_PAGE;
    assert(o2n_vmap_check(0, page, page, true, 0, page) == O2N_VMAP_OK);
    assert(o2n_vmap_check(-1, page, page, false, 0, 0) == O2N_VMAP_RANGE);
    assert(o2n_vmap_check(1, page, 2 * page, false, 0, 0) == O2N_VMAP_ALIGN);
    O2nVmapRun run = {page, 3 * page, 5 * page, 2, 3}, kept[2];
    assert(o2n_vmap_cut(&run, 2 * page, 3 * page, kept) == 2);
    assert(kept[0].voff == page && kept[0].size == page);
    assert(kept[1].voff == 3 * page && kept[1].poff == 7 * page);
    uint64_t offset = 0;
    assert(o2n_cpuaddr_in_pool(110, 10, 100, 20, &offset) == O2N_CPUADDR_IN);
    assert(offset == 10);
    assert(o2n_cpuaddr_in_pool(110, 11, 100, 20, &offset) == O2N_CPUADDR_CROSS);
    assert(o2n_cpuaddr_in_pool(120, 1, 100, 20, &offset) == O2N_CPUADDR_OUT);
    int32_t w, h, d;
    uint32_t bw, bh, bpb;
    int64_t row, image;
    while (scanf("%" SCNd32 " %" SCNd32 " %" SCNd32 " %" SCNu32
                 " %" SCNu32 " %" SCNu32 " %" SCNd64 " %" SCNd64,
                 &w, &h, &d, &bw, &bh, &bpb, &row, &image) == 8) {
        printf("%" PRIu64 "\\n", o2n_copy_extent(w, h, d, bw, bh, bpb, row, image));
    }
    return 0;
}
""")
            subprocess.run(["cc", "-std=gnu11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-ffunction-sections", "-fdata-sections", "-Wl,--gc-sections",
                            "-I", str(path), "-I", str(ROOT / "include"),
                            str(ROOT / "src/common/nvn_vmap.c"), str(path / "driver.c"),
                            "-o", str(path / "extent")], check=True)
            result = subprocess.run([str(path / "extent")], input="".join(
                " ".join(map(str, case)) + "\n" for case in cases),
                text=True, capture_output=True, check=True)
        actual = list(map(int, result.stdout.splitlines()))
        self.assertEqual(len(actual), len(cases))
        for value, (w, h, d, bw, bh, bpb, row, image) in zip(actual, cases):
            line = (w + bw - 1) // bw * bpb
            rows = (h + bh - 1) // bh
            stride = row or line
            plane = image or stride * rows
            expected = min(2**64 - 1, (d - 1) * plane + (rows - 1) * stride + line)
            self.assertEqual(value, expected)


if __name__ == "__main__":
    unittest.main()
