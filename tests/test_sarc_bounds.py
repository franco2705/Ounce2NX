"""SARC names must terminate within the filename table."""
import importlib.util
from pathlib import Path
import struct
import unittest

spec = importlib.util.spec_from_file_location(
    "o2n_shextract", Path(__file__).resolve().parents[1] / "tools/shaders/o2n_shextract.py")
extract = importlib.util.module_from_spec(spec)
spec.loader.exec_module(extract)


def archive(order):
    data = bytearray(0x48)
    data[:4] = b"SARC"
    struct.pack_into(order + "HHII", data, 4, 0x14, 0xfeff, len(data), 0x44)
    data[0x14:0x18] = b"SFAT"
    struct.pack_into(order + "HH", data, 0x18, 12, 1)
    struct.pack_into(order + "IIII", data, 0x20, 0, 0x01000000, 0, 4)
    data[0x30:0x34] = b"SFNT"
    struct.pack_into(order + "HH", data, 0x34, 8, 0)
    data[0x38:0x3c] = b"abc\0"
    data[0x44:0x48] = b"data"
    return data


class SarcBoundsTests(unittest.TestCase):
    def test_both_byte_orders(self):
        for order in ("<", ">"):
            with self.subTest(order=order):
                self.assertEqual(extract.sarc_members(archive(order)), [("abc", b"data")])

    def test_name_cannot_extend_into_payload(self):
        data = archive("<")
        data[0x38:0x44] = b"x" * 12
        self.assertEqual(extract.sarc_members(data), [])

    def test_name_offset_cannot_point_into_payload(self):
        data = archive("<")
        struct.pack_into("<I", data, 0x24, 0x01000003)
        self.assertEqual(extract.sarc_members(data), [])

    def test_missing_name_table_magic(self):
        data = archive("<")
        data[0x30:0x34] = b"xxxx"
        self.assertEqual(extract.sarc_members(data), [])
