"""The NVN state lookup requires a sorted, unique table."""
from pathlib import Path
import re
import unittest


class NvnStateTableTests(unittest.TestCase):
    def test_names_are_sorted_and_unique(self):
        source = (Path(__file__).resolve().parents[1] / "src/common/nvn_state.c").read_text()
        table = source.split("const O2nNvnEntry o2n_nvn_state_entries[] = {", 1)[1].split("};", 1)[0]
        names = re.findall(r"^\s*E\((\w+)\),\s*$", table, re.MULTILINE)
        self.assertTrue(names)
        self.assertEqual(names, sorted(set(names)))
        self.assertEqual(len(names), len(re.findall(r"\bE\(", table)))


if __name__ == "__main__":
    unittest.main()
