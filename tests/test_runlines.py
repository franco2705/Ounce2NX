"""Regression tests for streaming runtime log reports."""
import contextlib
import importlib.util
import io
from pathlib import Path
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location(
    "runlines", Path(__file__).resolve().parents[1] / "scripts/runlines.py")
runlines = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runlines)


class RunlinesTests(unittest.TestCase):
    def test_join_and_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "log"
            path.write_text("I mem: game threads waited 3 x 5 ms for memory\n"
                            "I pace: frame pacing: frames 1-60: 33.3 ms between presents\n"
                            "I pace:   presents by interval: 1 10, 2 20, 3 30\n",
                            encoding="utf-8")
            self.assertEqual(len(list(runlines.joined(path))), 2)
            report = runlines.report(path)
            self.assertIn("game threads waited 3 x 5 ms for memory", report)
            self.assertTrue(any("10/20/30" in line for line in report))

    def test_multiple_wrapped_lines_and_tag_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "log"
            path.write_text("I pace: first\nI pace:   second\nI pace:   third\n"
                            "I mem:   separate\nplain\n", encoding="utf-8")
            self.assertEqual(list(runlines.joined(path)),
                             ["I pace: first second third", "I mem:   separate", "plain"])

    def test_invalid_from_argument(self):
        for args in (["runlines", "--from"], ["runlines", "--from", "bad"],
                     ["runlines", "--from", "-1"]):
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(runlines.main(args), 2)


if __name__ == "__main__":
    unittest.main()
