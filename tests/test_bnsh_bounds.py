"""Reject BNSH variation tables outside the input before scanning them."""
import importlib.util
from pathlib import Path
import struct
import unittest

spec = importlib.util.spec_from_file_location(
    "o2n_shextract", Path(__file__).resolve().parents[1] / "tools/shaders/o2n_shextract.py")
extract = importlib.util.module_from_spec(spec)
spec.loader.exec_module(extract)


class BnshBoundsTests(unittest.TestCase):
    def test_truncated_variation_table(self):
        data = bytearray(0x100)
        data[0x60:0x64] = b"grsc"
        struct.pack_into("<I", data, 0x7c, 1 << 20)
        struct.pack_into("<Q", data, 0x80, 0x90)
        found = extract.Found("unused")
        extract.bnsh_shaders(data, 0, "test", found)
        self.assertEqual(found.skipped["BNSH with a damaged variation table"], 1)

    def test_last_pointer_fits(self):
        data = bytearray(0xc8)
        data[0x60:0x64] = b"grsc"
        struct.pack_into("<I", data, 0x7c, 1)
        struct.pack_into("<Q", data, 0x80, 0xb0)
        found = extract.Found("unused")
        extract.bnsh_shaders(data, 0, "test", found)
        self.assertFalse(found.skipped)

    def test_negative_base(self):
        found = extract.Found("unused")
        extract.bnsh_shaders(bytes(256), -1, "test", found)
        self.assertTrue(found.skipped)
