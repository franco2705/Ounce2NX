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

    def test_memory_summary_and_slowest_waits(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "log"
            lines = []
            for pool, duration in enumerate((20, 40, 30, 40, 25, 50)):
                lines.append(
                    f"I mem: memory pool {pool}: a GPU map of new memory waited "
                    f"{duration} ms: 10 KiB needed with 2 KiB free; the service "
                    "thread's own pass 3 ms, then 1 waits; 1 pieces mapped meanwhile; mapped")
            lines.extend([
                "I mem: memory pool 0: mapping 10 KiB of new memory for the GPU itself "
                "took 22 ms (2 KiB free at the start, made at once)",
                "I mem: memory: least free 4 MiB since the last status line (at 9 frames)",
                "I mem: memory: least free 0 MiB since the last status line (at 12 frames)",
            ])
            path.write_text("\n".join(lines), encoding="utf-8")
            report = runlines.report(path)
            self.assertIn("least free: 0 MiB (status line at frame 12)", report)
            self.assertTrue(any("6, 205 ms in all" in line for line in report))
            self.assertTrue(any("1, 22 ms in all (1 made at once)" in line for line in report))
            pools = [line.split(":")[0].strip() for line in report if line.startswith("  pool ")]
            self.assertEqual(pools, ["pool 5", "pool 1", "pool 3", "pool 2", "pool 4"])

    def test_invalid_from_argument(self):
        for args in (["runlines", "--from"], ["runlines", "--from", "bad"],
                     ["runlines", "--from", "-1"]):
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(runlines.main(args), 2)


if __name__ == "__main__":
    unittest.main()
