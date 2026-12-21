"""Shader module views must preserve entry offsets without copying blobs."""
import importlib.util
from pathlib import Path
import struct
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("o2n_pack_views", ROOT / "tools/host/o2n_shpack.py")
pack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pack)


class ShaderPackViewTests(unittest.TestCase):
    def test_input_pairs_with_windows_drives(self):
        import ntpath
        import posixpath

        self.assertEqual(pack.input_pair(r"C:\shaders:D:\metadata", ntpath.splitdrive),
                         (r"C:\shaders", r"D:\metadata"))
        self.assertEqual(pack.input_pair("dk:meta", posixpath.splitdrive), ("dk", "meta"))
        self.assertEqual(pack.input_pair("a:meta", ntpath.splitdrive), ("a", "meta"))
        with self.assertRaises(ValueError):
            pack.input_pair("missing", ntpath.splitdrive)

    def test_pack_with_replaced_and_retained_modules(self):
        import json
        import subprocess
        import sys
        import tempfile

        def module(value):
            data = bytearray(64)
            struct.pack_into("<6I", data, 0, pack.DKSH_MAGIC, 24, 8, 48, 24, 1)
            data[48:56] = bytes([value]) * 8
            return bytes(data)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dk, meta = root / "dk", root / "meta"
            dk.mkdir()
            meta.mkdir()
            keys = ["0000000000000001", "0000000000000002"]
            for key, value in zip(keys, (1, 2)):
                (dk / (key + ".dksh")).write_bytes(module(value))
                (meta / (key + ".json")).write_text(json.dumps({"stage": "vs"}))
            base, out = root / "base.pack", root / "out.pack"
            command = [sys.executable, str(ROOT / "tools/host/o2n_shpack.py")]
            pair = "dk:meta"
            subprocess.run(command + [str(base), pair], check=True, capture_output=True, cwd=root)
            (dk / (keys[0] + ".dksh")).write_bytes(module(3))
            (dk / (keys[1] + ".dksh")).unlink()
            subprocess.run(command + ["--base", str(base), str(out), pair],
                           check=True, capture_output=True, cwd=root)
            entries, _ = pack.read_pack(str(out))
            self.assertEqual(pack.entry_dksh(entries[keys[0]]), module(3))
            self.assertEqual(pack.entry_dksh(entries[keys[1]]), module(2))

    def test_truncated_module_views_are_rejected(self):
        for blob in (b"", bytes(7), bytes(8), bytes([0, 255]) + bytes(6)):
            with self.subTest(size=len(blob)), self.assertRaises(ValueError):
                pack.entry_dksh_view(blob)

    def test_module_view_shares_storage(self):
        header = struct.pack("<7Bx", 0, 1, 1, 0, 1, 0, 1)
        body = header + bytes(16)  # three binding pairs, one C2 record, padding
        module = bytes(range(64))
        blob = body + module
        view = pack.entry_dksh_view(blob)
        self.assertIs(view.obj, blob)
        self.assertEqual(bytes(view), module)
        self.assertEqual(pack.entry_dksh(blob), module)


if __name__ == "__main__":
    unittest.main()
