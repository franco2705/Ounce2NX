"""Reject damaged shader pack indexes before allocating or reading entries."""
import importlib.util
from pathlib import Path
import struct
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("o2n_shpack_test", ROOT / "tools/host/o2n_shpack.py")
pack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pack)


class ShaderPackIndexTests(unittest.TestCase):
    def test_excluded_entries_are_not_read(self):
        import io
        from unittest.mock import patch

        head = pack.MAGIC + struct.pack("<II", 2, pack.PACK_SCRATCH_SET)
        data = (head + struct.pack("<QII", 1, 48, 1000000)
                + struct.pack("<QII", 2, 1000048, 3) + bytes(1000000) + b"abc")
        reads = []

        class Reader(io.BytesIO):
            def read(self, size=-1):
                reads.append(size)
                return super().read(size)

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "shaders.pack"
            path.touch()
            with patch("builtins.open", return_value=Reader(data)):
                entries, _ = pack.read_pack(str(path), {"0000000000000001"})
        self.assertEqual(entries, {"0000000000000002": b"abc"})
        self.assertEqual(reads, [16, 32, 3])

    def test_module_constants_beyond_initial_window(self):
        import io

        module = bytearray(1 << 20)
        struct.pack_into("<I", module, 16, 2048)
        struct.pack_into("<I", module, 2064, 1)
        reads = []

        class Reader(io.BytesIO):
            def read(self, size=-1):
                reads.append(size)
                return super().read(size)

        self.assertTrue(pack.module_constants_at(Reader(module), 0, len(module)))
        self.assertEqual(reads, [24, 4])
        self.assertIsNone(pack.module_constants_at(Reader(module), 0, 100))

    def test_valid_and_corrupt_indexes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "shaders.pack"
            head = pack.MAGIC + struct.pack("<II", 1, pack.PACK_SCRATCH_SET)
            path.write_bytes(head + struct.pack("<QII", 7, 32, 3) + b"abc")
            entries, words = pack.read_pack(str(path))
            self.assertEqual(entries, {"0000000000000007": b"abc"})
            self.assertEqual(words, [pack.PACK_SCRATCH_SET])
            path.write_bytes(head + struct.pack("<QII", 7, 32, 8) + bytes(8))
            self.assertEqual(list(pack.pack_entries(str(path))), [])
            self.assertEqual(pack.entries_with_constants(str(path)), {"0000000000000007": False})
            for data in (head[:10], pack.MAGIC + struct.pack("<II", 0xffffffff, 0),
                         head + b"x", head + struct.pack("<QII", 7, 16, 1),
                         head + struct.pack("<QII", 7, 32, 4) + b"abc"):
                with self.subTest(data=data):
                    path.write_bytes(data)
                    with self.assertRaises(ValueError):
                        pack.read_pack(str(path))
                    with self.assertRaises(ValueError):
                        pack.entries_with_constants(str(path))
                    with self.assertRaises(SystemExit):
                        list(pack.pack_entries(str(path)))
                    self.assertIn("cannot be read", pack.fix_plan(str(path), [], []))


if __name__ == "__main__":
    unittest.main()
