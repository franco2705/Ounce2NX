"""Check bounded shader module section reads."""
import importlib.util
from pathlib import Path
import struct
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("o2n_shbuild_test", ROOT / "tools/shaders/o2n_shbuild.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


class ShaderModuleCodeTests(unittest.TestCase):
    def test_code_and_invalid_sections(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "shader.dksh"
            data = bytearray(128)
            struct.pack_into("<III", data, 8, 64, 16, 32)
            struct.pack_into("<II", data, 32, 5, 8)
            data[64:80] = b"0123456789abcdef"
            path.write_bytes(data)
            self.assertEqual(build.module_code(path), (8, bytes(data[64:80])))
            struct.pack_into("<I", data, 32, 1)
            path.write_bytes(data)
            self.assertEqual(build.module_code(path)[0], 0x58)
            for offset, value in ((8, 127), (12, 7), (16, 125), (36, 16)):
                bad = bytearray(data)
                struct.pack_into("<I", bad, offset, value)
                path.write_bytes(bad)
                self.assertIsNone(build.module_code(path))
            path.write_bytes(b"short")
            self.assertIsNone(build.module_code(path))
            self.assertIsNone(build.module_code(path.with_name("missing")))


if __name__ == "__main__":
    unittest.main()
