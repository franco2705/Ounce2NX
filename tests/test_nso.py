"""Synthetic NSO and LZ4 parser regression tests."""
import hashlib
from io import BytesIO
from pathlib import Path
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import o2n_nso as nso


class NsoTests(unittest.TestCase):
    def test_literals_and_overlapping_match(self):
        self.assertEqual(nso.lz4_block(b"\x30abc", 3), b"abc")
        self.assertEqual(nso.lz4_block(b"\x10a\x01\x00", 5), b"aaaaa")

    def test_long_overlapping_match(self):
        # Three literals, offset three, then a match extended by 255.
        block = b"\x3fabc\x03\x00\xff\x02"
        length = 15 + 255 + 2 + 4
        self.assertEqual(nso.lz4_block(block, 3 + length),
                         b"abc" + (b"abc" * ((length + 2) // 3))[:length])

    def test_malformed_blocks_raise_value_error(self):
        for data, size in ((b"\xf0", 15), (b"\x30ab", 3), (b"\x10a\x01", 5),
                           (b"\x10a\x00\x00", 5), (b"\x10a\x01\x00", 2),
                           (b"\x1fa\x01\x00", 20)):
            with self.subTest(data=data):
                with self.assertRaises(ValueError):
                    nso.lz4_block(data, size)

    def test_stock_marker_across_segments_and_late_errors(self):
        marker = nso.STOCK_UAM_TEXT
        chunks = (marker[:10], b"", marker[10:])
        header = bytearray(0x100)
        header[:4] = b"NSO0"
        offset = len(header)
        for i, chunk in enumerate(chunks):
            struct.pack_into("<I", header, 0x10 + 0x10 * i, offset)
            struct.pack_into("<I", header, 0x18 + 0x10 * i, len(chunk))
            struct.pack_into("<I", header, 0x60 + 4 * i, len(chunk))
            offset += len(chunk)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.nso"
            path.write_bytes(header + b"".join(chunks))
            self.assertTrue(nso.built_with_stock_uam(path))
            struct.pack_into("<I", header, 0x68, 0xffffffff)
            path.write_bytes(header + b"".join(chunks))
            with self.assertRaises(ValueError):
                nso.built_with_stock_uam(path)

    def test_segment_validation(self):
        header = bytearray(0x100)
        header[:4] = b"NSO0"
        for i in range(3):
            struct.pack_into("<I", header, 0x10 + 0x10 * i, 0x100)
        struct.pack_into("<I", header, 0x18, 4)
        struct.pack_into("<I", header, 0x60, 4)
        struct.pack_into("<I", header, 0xc, 8)
        header[0xa0:0xc0] = hashlib.sha256(b"test").digest()

        def read(h, decode=nso.lz4_block):
            return list(nso.iter_nso_file(BytesIO(h + b"test"), h, decode))

        self.assertEqual(read(header), [b"test", b"", b""])
        for offset, value in ((0xc, 0x40), (0x10, 0x80), (0xa0, 0)):
            bad = bytearray(header)
            struct.pack_into("<I", bad, offset, value)
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                read(bad)
        struct.pack_into("<I", header, 0xc, 1)
        with self.assertRaises(ValueError):
            read(header, lambda *_: b"x")

    def test_truncated_nso_segment(self):
        header = bytearray(0x100)
        header[:4] = b"NSO0"
        struct.pack_into("<I", header, 0x10, 0x100)
        struct.pack_into("<I", header, 0x18, 4)
        struct.pack_into("<I", header, 0x60, 4)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.nso"
            path.write_bytes(header + b"abc")
            with self.assertRaises(ValueError):
                nso.nso_segments(path)
            path.write_bytes(header + b"abcd")
            self.assertEqual(nso.nso_segments(path), b"abcd")


if __name__ == "__main__":
    unittest.main()
