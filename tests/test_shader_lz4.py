"""Check the shader extractor's portable LZ4 fallback."""
import hashlib
import importlib.util
import struct
import tempfile
from pathlib import Path
import unittest
import zlib
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    "o2n_shextract", Path(__file__).resolve().parents[1] / "tools/shaders/o2n_shextract.py")
extract = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(extract)


class ShaderLz4Tests(unittest.TestCase):
    def test_nso_image_offsets_hashes_and_bounds(self):
        header = bytearray(0x100)
        header[:4] = b"NSO0"
        struct.pack_into("<I", header, 0xc, 8)
        for i in range(3):
            struct.pack_into("<III", header, 0x10 + 16 * i, 0x100 + 4 * i, 0x1000 * i, 4)
            struct.pack_into("<I", header, 0x60 + 4 * i, 4)
        header[0xa0:0xc0] = hashlib.sha256(b"abcd").digest()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "main"
            path.write_bytes(header + b"abcdefghijkl")
            image = extract.nso_image(path)
            self.assertEqual(image[:4], b"abcd")
            self.assertEqual(image[0x1000:0x1004], b"efgh")
            self.assertEqual(image[0x2000:0x2004], b"ijkl")
            path.write_bytes(header + b"Xbcdefghijkl")
            with self.assertRaises(ValueError):
                extract.nso_image(path)
            # A truncated later file segment must fail before image allocation.
            struct.pack_into("<I", header, 0x30, 0xfffffff0)
            path.write_bytes(header + b"abcdefghijkl")
            with patch.object(extract, "bytearray", create=True) as alloc:
                with self.assertRaises(ValueError):
                    extract.nso_image(path)
                alloc.assert_not_called()
            struct.pack_into("<I", header, 0x30, 0x108)
            struct.pack_into("<I", header, 0x34, 0xfffff000)
            path.write_bytes(header + b"abcdefghijkl")
            with self.assertRaises(ValueError):
                extract.nso_image(path)

    def test_shader_key_uses_normalized_header_and_code(self):
        ctl = bytes(range(0x48))
        code = bytearray(range(256)) * 1024
        expected = hashlib.sha256(ctl[:0x30] + bytes(4) + ctl[0x34:] + code).hexdigest()[:16]
        for data in (code, bytes(code), memoryview(code)):
            self.assertEqual(extract.shader_key(ctl, data), expected)
        changed = bytearray(ctl)
        changed[0x30:0x34] = b"xxxx"
        self.assertEqual(extract.shader_key(changed, code), expected)

    def test_kt_chunk_lengths(self):
        def archive(data, expected, compressed):
            chunk = struct.pack("<I", len(data)) + data if compressed else data
            header = struct.pack("<IIII", 0x10000, 1, expected, len(chunk))
            return header + bytes(128 - len(header)) + chunk

        payload = b"A" * 1000
        packed = zlib.compress(payload)
        self.assertEqual(extract.kt_gz(archive(packed, len(payload), True)), payload)
        self.assertEqual(extract.kt_gz(archive(payload, len(payload), False)), payload)
        self.assertIsNone(extract.kt_gz(archive(packed, 999, True)))
        self.assertIsNone(extract.kt_gz(archive(packed[:-1], len(payload), True)))
        damaged = bytearray(archive(packed, len(payload), True))
        struct.pack_into("<I", damaged, 128, len(packed) + 1)
        self.assertIsNone(extract.kt_gz(damaged))

    def test_short_final_idrk_lz4_block(self):
        block = struct.pack("<H", 2) + bytes(8) + b"\x10A"
        with patch.object(extract, "lz4_block", extract._lz4_py):
            self.assertEqual(extract.idrk_data(block, 0, len(block), 0x500000), b"A")
        with self.assertRaises(ValueError):
            extract._lz4_checked(b"\x10A", 0x4000)
        with self.assertRaises(ValueError):
            extract.idrk_data(block[:-1], 0, len(block) - 1, 0x500000)

    def test_invalid_idrk_bounds(self):
        header = bytearray(0x30)
        header[:8] = extract.IDRK
        struct.pack_into("<QQ", header, 8, 0x30, 1)
        with self.assertRaises(ValueError):
            list(extract.idrk_entries(header))
        with self.assertRaises(ValueError):
            list(extract.idrk_entries(b"prefix" + extract.IDRK))

    def test_overlapping_and_truncated_blocks(self):
        self.assertEqual(extract._lz4_py(b"\x3fabc\x03\x00\xff\x02", 279),
                         (b"abc" * 93))
        for data, size in ((b"\xf0", 15), (b"\x10a\x00\x00", 5),
                           (b"\x10a\x02\x00", 5), (b"\x30ab", 3)):
            with self.subTest(data=data), self.assertRaises(ValueError):
                extract._lz4_py(data, size)


if __name__ == "__main__":
    unittest.main()
