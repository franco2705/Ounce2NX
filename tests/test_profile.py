"""Host-only regression tests for profile parsing."""
import os
import struct
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import o2n_profile as profile


class ProfileTests(unittest.TestCase):
    def test_movie_fps_rejects_non_ascii_and_oversized_numbers(self):
        for value in ("²", "１２", "9" * 5000, "0", "241"):
            with self.subTest(value=value[:20]):
                self.assertIsNotNone(profile.movie_problem("movie_fps", value))
        for value in ("original", "1", "30", "240"):
            self.assertIsNone(profile.movie_problem("movie_fps", value))

    def test_movie_size_rejects_invalid_dimensions(self):
        for value in ("１２８０x720", "9" * 5000 + "x720", "15x720", "1281x720"):
            self.assertIsNotNone(profile.movie_problem("movie_size", value))
        self.assertIsNone(profile.movie_problem("movie_size", "1280x720"))

    def test_utf8_profiles_and_invalid_encoding(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "profile.ini"
            path.write_text("name = Niñez\n", encoding="utf-8-sig")
            self.assertEqual(profile.lines(str(path))[0][1], "name = Niñez")
            path.write_bytes(b"name = \xff")
            with self.assertRaises(profile.ProfileError):
                profile.lines(str(path))

    def test_version_folders_are_canonical(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "profile.ini").write_text("name = Test\n", encoding="utf-8")
            for name in ("0", "123", "001", "²", "１２", "x"):
                (root / "versions" / name).mkdir(parents=True)
            self.assertEqual(profile.versions(tmp), [0, 123])
            with patch.dict(os.environ, {profile.PIN_ENV: f"{root.name}:123"}):
                self.assertEqual(profile.chosen_version(tmp), 123)
            with patch.dict(os.environ, {profile.PIN_ENV: f"{root.name}:²"}):
                self.assertEqual(profile.chosen_version(tmp), 123)
                # Invalid pins fall back to the locally selected version.

    def test_matching_versions_reuses_module_headers(self):
        ids = {1: [("main", "11" * 8)], 2: [("main", "22" * 8)]}
        with patch.object(profile, "versions", return_value=[1, 2]), \
                patch.object(profile, "module_ids", side_effect=lambda _, v: ids[v]), \
                patch.object(profile, "nso_module_id", return_value=bytes.fromhex("11" * 32)) as read:
            self.assertEqual(profile.matching_version("profile", "/dump/exefs"), 1)
            read.assert_called_once_with("/dump/exefs/main")

    def test_nrr_hash_tables_for_both_layouts(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp) / ".nrr"
            directory.mkdir()
            for version, at in ((0, 0x340), (1, 0x4c0)):
                with self.subTest(version=version):
                    data = bytearray(at + 8 + 32)
                    data[:4] = b"NRR0"
                    data[5] = version
                    struct.pack_into("<II", data, at, at + 8, 1)
                    data[at + 8:] = bytes(range(32))
                    path = directory / "test.nrr"
                    path.write_bytes(data)
                    self.assertEqual(profile.nrr_hashes(tmp), {bytes(range(32)).hex()})
                    struct.pack_into("<II", data, at, 4, 1)
                    path.write_bytes(data)
                    self.assertIsNone(profile.nrr_hashes(tmp))
                    path.unlink()

    def test_dump_version_rejects_noncanonical_paths(self):
        self.assertEqual(profile.dump_version("/dump/updates/123/exefs"), 123)
        self.assertEqual(profile.dump_version("/dump/base/exefs"), 0)
        for name in ("001", "²", "１２"):
            self.assertIsNone(profile.dump_version(f"/dump/updates/{name}/exefs"))


if __name__ == "__main__":
    unittest.main()
