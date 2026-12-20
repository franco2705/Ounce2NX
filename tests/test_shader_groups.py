"""Shader compilation deduplication must preserve the compiler stage."""
import contextlib
import io
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/shaders"))
import o2n_shbuild as shbuild


class ShaderGroupTests(unittest.TestCase):
    def test_reuses_any_cached_member_of_group(self):
        with tempfile.TemporaryDirectory() as work:
            dksh = Path(work) / "dksh"
            dksh.mkdir()
            (dksh / "cached.dksh").write_bytes(b"compiled")
            opts = SimpleNamespace(work=work, j=2, maxregs={})

            class Compiler:
                kept = 0
                changes = SimpleNamespace(learned={})

                def __init__(self, _opts):
                    pass

                def reused(self, job):
                    if job["key"] == "cached":
                        return "cached", 0, "", 1, ""
                    return None

                def fresh(self, job):
                    raise AssertionError("cached group was recompiled")

            jobs = [{"key": "new", "stage": "vs"}, {"key": "cached", "stage": "vs"}]
            results = {}
            with patch.object(shbuild, "Compiler", Compiler), \
                    patch.object(shbuild, "read_glsl", return_value=b"same source"), \
                    patch.object(shbuild, "save_learned"), contextlib.redirect_stdout(io.StringIO()):
                shbuild.compile_all(opts, results, jobs)
            self.assertEqual((dksh / "new.dksh").read_bytes(), b"compiled")
            self.assertEqual(set(results), {"new", "cached"})

    def test_same_source_different_stages(self):
        with tempfile.TemporaryDirectory() as work:
            (Path(work) / "dksh").mkdir()
            opts = SimpleNamespace(work=work, j=2, maxregs={})
            calls = []

            class Compiler:
                kept = 0
                changes = SimpleNamespace(learned={})

                def __init__(self, _opts):
                    pass

                def reused(self, job):
                    return None

                def fresh(self, job):
                    calls.append(job["stage"])
                    (Path(work) / "dksh" / (job["key"] + ".dksh")).write_text(job["stage"])
                    return job["key"], 0, "", 0, ""

            jobs = [{"key": "a", "stage": "vs"}, {"key": "b", "stage": "ps"},
                    {"key": "c", "stage": "vs"}]
            results = {}
            with patch.object(shbuild, "Compiler", Compiler), \
                    patch.object(shbuild, "read_glsl", return_value=b"same source"), \
                    patch.object(shbuild, "save_learned"), contextlib.redirect_stdout(io.StringIO()):
                shbuild.compile_all(opts, results, jobs)
            self.assertCountEqual(calls, ["vs", "ps"])
            self.assertEqual((Path(work) / "dksh/a.dksh").read_text(), "vs")
            self.assertEqual((Path(work) / "dksh/b.dksh").read_text(), "ps")
            self.assertEqual((Path(work) / "dksh/c.dksh").read_text(), "vs")
            self.assertEqual(set(results), {"a", "b", "c"})


if __name__ == "__main__":
    unittest.main()
