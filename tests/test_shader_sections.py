"""GLSLC section tables must fit inside their declared output."""
import importlib.util
from pathlib import Path
import struct
import unittest

spec = importlib.util.spec_from_file_location(
    "o2n_shextract", Path(__file__).resolve().parents[1] / "tools/shaders/o2n_shextract.py")
extract = importlib.util.module_from_spec(spec)
spec.loader.exec_module(extract)


class ShaderSectionTests(unittest.TestCase):
    def output(self):
        data = bytearray(0x190)
        struct.pack_into("<I", data, 0x30, extract.NVN2_VERSION)
        struct.pack_into("<I", data, 0x5c, len(data))
        struct.pack_into("<I", data, 0x64, 1)
        struct.pack_into("<3I", data, 0xa8, 0x50, 0x140, 0)
        struct.pack_into("<4I", data, 0xa8 + 0x30, 0, 0x48, 8, 0x48)
        return data

    def test_valid_output_at_nonzero_offset(self):
        data = self.output()
        self.assertEqual(extract.glslc_sections(b"prefix" + data, 6),
                         [(bytes(0x48), bytes(8))])

    def test_table_outside_declared_output(self):
        data = self.output()
        struct.pack_into("<I", data, 0x5c, 0x90)
        struct.pack_into("<I", data, 0xa8 + 8, 1)
        self.assertIsNone(extract.glslc_sections(data, 0))

    def test_negative_offset(self):
        self.assertIsNone(extract.glslc_sections(self.output(), -1))
