"""Check copy extent arithmetic against Python's unbounded integers."""
import ctypes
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
        source = (ROOT / "src/common/nvn_vmap.c").read_text()
        start = source.index("uint64_t o2n_copy_extent(")
        end = source.index("\n/*", start)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "extent.c").write_text("#include <stdint.h>\n" + source[start:end])
            subprocess.run(["cc", "-std=gnu11", "-shared", "-fPIC", "-O2",
                            str(path / "extent.c"), "-o", str(path / "extent.so")], check=True)
            fn = ctypes.CDLL(str(path / "extent.so")).o2n_copy_extent
            fn.argtypes = [ctypes.c_int32] * 3 + [ctypes.c_uint32] * 3 + [ctypes.c_int64] * 2
            fn.restype = ctypes.c_uint64
            rng = random.Random(71)
            cases = [(1, 3, 1, 1, 1, 1, 2**63 - 1, 0),
                     (1, 3, 2, 1, 1, 1, 2**63 - 1, 0),
                     (4, 4, 1, 1, 1, 4, 0, 0)]
            for _ in range(500):
                cases.append((rng.randrange(1, 2**31), rng.randrange(1, 2**31),
                              rng.randrange(1, 2**31), rng.randrange(1, 100),
                              rng.randrange(1, 100), rng.randrange(1, 2**32),
                              rng.randrange(0, 2**63), rng.randrange(0, 2**63)))
            for w, h, d, bw, bh, bpb, row, image in cases:
                line = (w + bw - 1) // bw * bpb
                rows = (h + bh - 1) // bh
                stride = row or line
                plane = image or stride * rows
                expected = min(2**64 - 1, (d - 1) * plane + (rows - 1) * stride + line)
                self.assertEqual(fn(w, h, d, bw, bh, bpb, row, image), expected)


if __name__ == "__main__":
    unittest.main()
