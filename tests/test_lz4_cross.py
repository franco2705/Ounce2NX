"""Compare the native LZ4 codec with the independent Python NSO decoder."""
import ctypes
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from o2n_nso import lz4_block


@unittest.skipUnless(os.name == "posix" and shutil.which("cc"), "requires a host C compiler")
class Lz4CrossTests(unittest.TestCase):
    def test_seeded_round_trips(self):
        with tempfile.TemporaryDirectory() as tmp:
            library = Path(tmp) / "codec.so"
            subprocess.run(
                ["cc", "-O2", "-shared", "-fPIC", "-I", str(ROOT / "include"),
                 str(ROOT / "src/common/codec.c"), str(ROOT / "src/common/util.c"),
                 "-o", str(library)], check=True)
            lib = ctypes.CDLL(str(library))
            p, size_t = ctypes.c_void_p, ctypes.c_size_t
            lib.o2n_lz4_compress.argtypes = [p, size_t, p, size_t, p]
            lib.o2n_lz4_compress.restype = size_t
            lib.o2n_lz4_decompress.argtypes = [p, size_t, p, size_t]
            lib.o2n_lz4_decompress.restype = ctypes.c_long
            rng = random.Random(1832)
            table = (ctypes.c_uint16 * 4096)()
            for i in range(160):
                n = rng.choice((rng.randrange(100), rng.randrange(100, 4096),
                                rng.randrange(4096, 65537)))
                if i % 3 == 0:
                    data = rng.randbytes(n)
                elif i % 3 == 1:
                    data = bytes(rng.randrange(4) for _ in range(n))
                else:
                    block = rng.randbytes(rng.randrange(1, 100))
                    data = (block * ((n + len(block) - 1) // len(block)))[:n]
                with self.subTest(case=i, size=n):
                    src = ctypes.create_string_buffer(data)
                    packed = ctypes.create_string_buffer(n + n // 255 + 32)
                    count = lib.o2n_lz4_compress(src, n, packed, len(packed), table)
                    self.assertGreater(count, 0)
                    self.assertEqual(lz4_block(packed.raw[:count], n), data)
                    decoded = ctypes.create_string_buffer(n + 1)
                    self.assertEqual(lib.o2n_lz4_decompress(packed, count, decoded, n), n)
                    self.assertEqual(decoded.raw[:n], data)


if __name__ == "__main__":
    unittest.main()
