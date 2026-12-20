"""Synthetic tests for NUP table validation."""
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location(
    "o2n_nup", Path(__file__).resolve().parents[1] / "tools/host/o2n_nup.py")
nup = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(nup)


class NupTests(unittest.TestCase):
    def test_short_table_is_reported_as_format_error(self):
        toc = b"x"
        header = nup.SUPER.pack(b"NUP\x01", nup.SUPER.size, 1, nup.SUPER.size, len(toc),
                                hashlib.sha256(toc).digest(), 144, 144, 1, 0, bytes(16), bytes(32))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "short.nup"
            path.write_bytes((header + toc).ljust(144, b"\0"))
            with self.assertRaises(nup.Error) as caught:
                nup.Nup(path)
            self.assertEqual(caught.exception.code, "bad_nup")

    def test_deep_tree_and_cycle(self):
        obj = nup.Nup.__new__(nup.Nup)
        obj.ndirs = 5000
        obj.files = []
        obj.slots = tuple(range(1, obj.ndirs))
        obj.dirs = [(str(i).encode(), i, 1) for i in range(obj.ndirs - 1)]
        obj.dirs.append((b"last", 0, 0))
        obj._tree()
        obj.dirs[-1] = (b"last", len(obj.slots), 1)
        obj.slots += (0,)
        with self.assertRaises(nup.Error):
            obj._tree()


if __name__ == "__main__":
    unittest.main()
