"""Check LINKDATA entries before slicing the mapped archive."""
import importlib.util
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "o2n_shextract", Path(__file__).resolve().parents[1] / "tools/shaders/o2n_shextract.py")
extract = importlib.util.module_from_spec(spec)
spec.loader.exec_module(extract)


class LinkdataBoundsTests(unittest.TestCase):
    def test_valid_and_truncated_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "LINKDATA.BIN"
            path.write_bytes(b"data")
            index = (struct.pack("<4Q", 0, 4, 0, 0)
                     + struct.pack("<4Q", 2, 4, 0, 0)
                     + struct.pack("<4Q", 0, 8, 5, 1) + b"x")
            path.with_suffix(".IDX").write_bytes(index)
            found = extract.Found("unused")
            with patch.object(extract, "scan_blob") as scan:
                extract.linkdata_shaders(path, "test", found)
            scan.assert_called_once_with(b"data", "test#0", found)
            self.assertEqual(found.skipped["LINKDATA entry outside the file"], 2)
            self.assertEqual(found.skipped["LINKDATA index has a partial entry"], 1)

    def test_empty_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "LINKDATA.BIN"
            path.write_bytes(b"")
            path.with_suffix(".IDX").write_bytes(struct.pack("<4Q", 0, 1, 0, 0))
            extract.linkdata_shaders(path, "test", extract.Found("unused"))
