"""Exercise the host packer with synthetic files only."""
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    "o2n_romfs_pack", Path(__file__).resolve().parents[1] / "tools/host/o2n_romfs_pack.py")
pack = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pack)


class RomfsPackTests(unittest.TestCase):
    def test_index_chunks_preserve_alignment(self):
        entries = [("folder/file%05d" % i, i, 0, False) for i in range(5000)]
        offs, total, sizes = pack.layout(entries)
        chunks = list(pack.index_chunks(entries, offs, total, sizes))
        self.assertGreater(len(chunks), 1)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "index"
            path.write_bytes(b"".join(chunks))
            actual_sizes, actual = pack.read_index(path)
            self.assertEqual(actual_sizes, sizes)
            self.assertEqual(actual, [(e[0], off, e[1], False)
                                      for e, off in zip(entries, offs)])

    def test_layout_rejects_oversized_parts_before_allocation(self):
        with patch.object(pack, "PART_SIZE", 32), patch.object(pack, "PART_MAX", 2):
            self.assertEqual(pack.layout([("a", 64, 0, False)]), ([0], 64, [32, 32]))
            for size in (65, 1 << 100, -1):
                with self.subTest(size=size), self.assertRaises(pack.Error):
                    pack.layout([("a", size, 0, False)])

    def test_unreadable_directory_is_not_silently_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(pack.os, "scandir", side_effect=PermissionError(13, "denied", tmp)):
                with self.assertRaises(pack.Error):
                    pack.tree(tmp)

    @unittest.skipUnless(hasattr(os, "symlink"), "requires symlinks")
    def test_directory_link_is_not_silently_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "real").mkdir()
            try:
                (root / "link").symlink_to(root / "real", target_is_directory=True)
            except OSError as e:
                self.skipTest(str(e))
            with self.assertRaises(pack.Error):
                pack.tree(tmp)

    def test_round_trip_across_parts_and_incremental_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, out = root / "source", root / "output"
            src.mkdir()
            (src / "empty").mkdir()
            (src / "a").write_bytes(b"A" * 45)
            (src / "zero").write_bytes(b"")
            (src / "z").write_bytes(b"Z" * 21)
            with patch.object(pack, "PART_SIZE", 32):
                sizes, written = pack.build(str(src), str(out), log=lambda _: None)
                self.assertTrue(written)
                self.assertGreater(len(sizes), 1)
                self.assertFalse(pack.build(str(src), str(out), log=lambda _: None)[1])
            index_sizes, entries = pack.read_index(out / "index")
            self.assertEqual(index_sizes, sizes)
            data = b"".join((out / str(i)).read_bytes() for i in range(len(sizes)))
            for name, offset, size, is_dir in entries:
                if is_dir:
                    self.assertTrue((src / name).is_dir())
                else:
                    self.assertEqual(data[offset:offset + size], (src / name).read_bytes())

    def test_reject_output_inside_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)
            (src / "index").write_bytes(b"original")
            for out in (src, src / "packed"):
                with self.assertRaises(pack.Error):
                    pack.build(str(src), str(out))
            self.assertEqual((src / "index").read_bytes(), b"original")

    def test_index_rejects_invalid_paths(self):
        import struct
        header = pack.MAGIC + struct.pack("<IIQQ", 1, 1, 16, 16)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "index"
            for name in (b"", b"/a", b"a/../b", b"a//b", b"a\0b", b"\xff",
                         b"a" * pack.PATH_MAX):
                with self.subTest(name=name):
                    path.write_bytes(header + struct.pack("<QQHH", 0, 1, 0, len(name)) + name)
                    with self.assertRaises(pack.Error):
                        pack.read_index(path)
            path.write_bytes(header + struct.pack("<QQHH", 0, 1, 0, 5) + b"a")
            with self.assertRaises(pack.Error):
                pack.read_index(path)

    def test_index_rejects_trailing_data_and_short_parts(self):
        import struct
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "index"
            header = pack.MAGIC + struct.pack("<IIQ", 0, 1, 16)
            valid = header + struct.pack("<Q", 16)
            path.write_bytes(valid)
            self.assertEqual(pack.read_index(path), ([16], []))
            for data in (header + b"\0", valid + b"x"):
                path.write_bytes(data)
                with self.assertRaises(pack.Error):
                    pack.read_index(path)

    def test_corrupt_index_rebuilds(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, out = root / "src", root / "out"
            src.mkdir()
            (src / "file").write_bytes(b"abc")
            pack.build(str(src), str(out), log=lambda _: None)
            index = out / pack.INDEX
            original = index.read_bytes()
            index.write_bytes(bytes([original[0] ^ 1]) + original[1:])
            self.assertTrue(pack.build(str(src), str(out), log=lambda _: None)[1])
            self.assertEqual(index.read_bytes(), original)
            self.assertFalse(pack.build(str(src), str(out), log=lambda _: None)[1])

    def test_invalid_record_rebuilds(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src, out = root / "src", root / "out"
            src.mkdir()
            (src / "file").write_bytes(b"abc")
            pack.build(str(src), str(out), log=lambda _: None)
            (out / pack.RECORD).write_text("[]", encoding="utf-8")
            self.assertTrue(pack.build(str(src), str(out), log=lambda _: None)[1])


if __name__ == "__main__":
    unittest.main()
