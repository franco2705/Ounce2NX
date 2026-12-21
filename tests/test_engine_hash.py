"""Regression tests for bounded-memory engine file hashing."""
import hashlib
import importlib.util
import io
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class EngineHashTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("o2n_engine_test", ROOT / "tools/engine/o2n_engine.py")
        cls.engine = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.engine)

    def test_hash_reads_bounded_chunks(self):
        data = b"0123456789abcdef" * 150000

        class BoundedReader(io.BytesIO):
            def read(self, size=-1):
                if not 0 < size <= 1 << 20:
                    raise AssertionError("unbounded read")
                return super().read(size)

        with patch("builtins.open", return_value=BoundedReader(data)):
            self.assertEqual(self.engine.file_hash("unused"), hashlib.sha1(data).hexdigest())

    def test_unreadable_file(self):
        with patch("builtins.open", side_effect=OSError("unavailable")):
            self.assertIsNone(self.engine.file_hash("unused"))


if __name__ == "__main__":
    unittest.main()
