"""Archive path validation for the desktop fetcher."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location(
    "o2n_fetch", Path(__file__).resolve().parents[1] / "tools/engine/o2n_fetch.py")
fetch = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fetch)


class FetchTests(unittest.TestCase):
    def test_portable_names(self):
        self.assertEqual(fetch.safe_name("root/./folder/file.txt"), ["root", "folder", "file.txt"])
        for name in ("../x", "/x", "C:/x", "root/a:b", "root/NUL.txt",
                     "root/COM1", "root/file.", "root/file ", "root/a\\b", "root/a\0b"):
            with self.subTest(name=name):
                with self.assertRaises(fetch.Failure):
                    fetch.safe_name(name)

    def test_invalid_source_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / fetch.SOURCE_FILE).write_text("[]", encoding="utf-8")
            with self.assertRaises(fetch.Failure) as caught:
                fetch.read_source(tmp)
            self.assertEqual(caught.exception.code, "not_downloaded")


if __name__ == "__main__":
    unittest.main()
