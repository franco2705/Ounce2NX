"""Invalid transfer ranges must not truncate a destination."""
import sys
from pathlib import Path
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import o2n_card as card


class CardRangeTests(unittest.TestCase):
    def test_copy_checks_range_before_opening_destination(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = Path(tmp) / "src", Path(tmp) / "dst"
            src.write_bytes(b"abcd")
            dst.write_bytes(b"keep")
            for base, size in ((-1, 1), (0, -1), (3, 2), (5, 0)):
                with self.subTest(base=base, size=size), self.assertRaises(card.CardError):
                    card.copy_range(src, base, size, dst)
                self.assertEqual(dst.read_bytes(), b"keep")
            card.copy_range(src, 1, 2, dst)
            self.assertEqual(dst.read_bytes(), b"bc")
            self.assertEqual(card.checked_range(src, 4, None), 0)
            with self.assertRaises(card.CardError):
                card.checked_range(src, 5, None)
