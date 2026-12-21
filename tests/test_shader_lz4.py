"""Check the shader extractor's portable LZ4 fallback."""
import importlib.util
from pathlib import Path
import unittest

SPEC = importlib.util.spec_from_file_location(
    "o2n_shextract", Path(__file__).resolve().parents[1] / "tools/shaders/o2n_shextract.py")
extract = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(extract)


class ShaderLz4Tests(unittest.TestCase):
    def test_overlapping_and_truncated_blocks(self):
        self.assertEqual(extract._lz4_py(b"\x3fabc\x03\x00\xff\x02", 279),
                         (b"abc" * 93))
        for data, size in ((b"\xf0", 15), (b"\x10a\x00\x00", 5),
                           (b"\x10a\x02\x00", 5), (b"\x30ab", 3)):
            with self.subTest(data=data), self.assertRaises(ValueError):
                extract._lz4_py(data, size)


if __name__ == "__main__":
    unittest.main()
