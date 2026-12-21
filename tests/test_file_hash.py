"""Regression tests for bounded file hashing."""
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import o2n_hash


class FileHashTests(unittest.TestCase):
    def test_empty_and_multichunk_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "file"
            for data in (b"", bytes(range(256)) * 8193):
                path.write_bytes(data)
                self.assertEqual(o2n_hash.sha256_file(path), hashlib.sha256(data).hexdigest())

    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(OSError):
                o2n_hash.sha256_file(Path(tmp) / "missing")


if __name__ == "__main__":
    unittest.main()
