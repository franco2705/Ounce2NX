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
    def test_reads_only_required_sections(self):
        import io
        from unittest.mock import patch

        data = bytearray(1 << 20)
        struct.pack_into("<III", data, 8, 4096, 16, 128)
        struct.pack_into("<II", data, 128, 5, 0)
        data[4096:4112] = b"0123456789abcdef"
        reads = []

        class Reader(io.BytesIO):
            def read(self, size=-1):
                reads.append((self.tell(), size))
                return super().read(size)

        with patch("builtins.open", return_value=Reader(data)):
            self.assertEqual(build.module_code("unused"), (0, b"0123456789abcdef"))
        self.assertEqual(reads, [(0, 20), (128, 8), (4096, 16)])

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

class ShaderModuleRuleTests(unittest.TestCase):
    def test_rules_share_module_read(self):
        from unittest.mock import patch
        changes = build.UamChanges.__new__(build.UamChanges)
        changes.learned = {}
        rules = [[("module", build.neg_add_code), ("module", build.branch_to_start_code)]]
        changes.steps = lambda _: rules
        changes.id_of = lambda *_: "old"
        with patch.object(build, "module_code", return_value=(0, bytes(32))) as read:
            self.assertTrue(changes.keeps({"rc": 0}, b"", "module"))
            read.assert_called_once_with("module")
        with patch.object(build, "module_code", return_value=None) as read:
            self.assertFalse(changes.keeps({"rc": 0}, b"", "module"))
            read.assert_called_once_with("module")


if __name__ == "__main__":
    unittest.main()
