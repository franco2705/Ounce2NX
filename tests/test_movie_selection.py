"""Selecting a movie should avoid probing unrelated files."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    "o2n_movies", Path(__file__).resolve().parents[1] / "tools/host/o2n_movies.py")
movies = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(movies)


class MovieSelectionTests(unittest.TestCase):
    def test_only_selected_movies_are_probed(self):
        a = SimpleNamespace(only=["clip"], romfs="romfs", work="work", max=(1280, 720), fps=30)
        entries = [SimpleNamespace(path="archive#clip"), SimpleNamespace(path="other")]
        info = {"video": {"width": 1920, "height": 1080, "r_frame_rate": "30/1"}}
        with patch.object(movies, "head_info", return_value=info) as probe:
            self.assertEqual(movies.movies_to_encode(a, entries), entries[:1])
        probe.assert_called_once_with("romfs", entries[0], "work")
        self.assertFalse(hasattr(entries[1], "info"))


if __name__ == "__main__":
    unittest.main()
