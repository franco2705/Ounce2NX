"""Check BAHS control-header exclusion against a direct interval scan."""
import importlib.util
from pathlib import Path
import random
import unittest

spec = importlib.util.spec_from_file_location(
    "o2n_shextract", Path(__file__).resolve().parents[1] / "tools/shaders/o2n_shextract.py")
extract = importlib.util.module_from_spec(spec)
spec.loader.exec_module(extract)


class BahsEntriesTests(unittest.TestCase):
    def test_boundaries_and_overlaps(self):
        candidates = {a: (c, None, None) for a, c in
                      ((9, 10), (10, 10), (70, 50), (121, 50), (122, 50), (123, 50))}
        self.assertEqual(extract.bahs_entries(candidates), {9, 122, 123})

    def test_matches_direct_scan(self):
        rng = random.Random(42)
        for count in (0, 1, 10, 100, 500):
            candidates = {rng.randrange(10000): (rng.randrange(10000), None, None)
                          for _ in range(count)}
            starts = [v[0] for v in candidates.values()]
            expected = {a for a in candidates
                        if not any(c <= a < c + extract.KEY_CTL for c in starts)}
            self.assertEqual(extract.bahs_entries(candidates), expected)
