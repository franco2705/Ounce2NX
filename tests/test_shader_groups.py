"""Shader compilation deduplication must preserve the compiler stage."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/shaders"))
import o2n_shbuild as shbuild


class ShaderGroupTests(unittest.TestCase):
    def test_image_formats_reads_each_shader_once(self):
        src = (b"layout (binding = 1, r8) uniform image2D a_i_tcb_48_x; "
               b"imageLoad(a_i_tcb_48_x, x); "
               b"layout (binding = 2, r8) uniform image2D b_i_tcb_4A_x; "
               b"imageLoad(b_i_tcb_4A_x, x);")
        opts = SimpleNamespace(image_lines=["k 0 0x25", "k 1 0x26"])
        jobs = [{"key": "k"}]
        with patch.object(shbuild, "read_glsl", return_value=src) as read:
            changed, notes = shbuild.image_formats(opts, jobs)
        read.assert_called_once_with(opts, "k")
        self.assertEqual(changed, jobs)
        self.assertEqual(len(notes), 2)

    def test_missing_translation_is_scheduled_again(self):
        with tempfile.TemporaryDirectory() as work:
            gd = Path(work) / "glsl"
            gd.mkdir()
            opts = SimpleNamespace(work=work)
            (gd / "k.json").write_text("{}")
            self.assertFalse(shbuild.has_glsl(opts, "k"))
            (gd / "k.glsl.gz").write_bytes(b"")
            self.assertFalse(shbuild.has_glsl(opts, "k"))
            (gd / "k.glsl").write_bytes(b"source")
            self.assertTrue(shbuild.has_glsl(opts, "k"))
            self.assertEqual(shbuild.read_glsl(opts, "k"), b"source")
            (gd / "k.json").write_bytes(b"")
            self.assertFalse(shbuild.has_glsl(opts, "k"))

    def test_damaged_glsl_archive_is_reported_or_uses_plain_source(self):
        with tempfile.TemporaryDirectory() as work:
            gd = Path(work) / "glsl"
            gd.mkdir()
            opts = SimpleNamespace(work=work)
            (gd / "k.glsl.gz").write_bytes(b"broken gzip")
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    shbuild.read_glsl(opts, "k")
            (gd / "k.glsl").write_bytes(b"source")
            self.assertEqual(shbuild.read_glsl(opts, "k"), b"source")

    def test_group_hash_avoids_reloading_unchanged_source(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root / "comp").mkdir()
            (root / "dksh").mkdir()
            digest = hashlib.sha1(b"source").hexdigest()
            (root / "comp/k.json").write_text(json.dumps(
                {"glsl": digest, "uam": "compiler", "stage": "vs", "rc": 0}))
            (root / "dksh/k.dksh").write_bytes(b"compiled")
            compiler = shbuild.Compiler.__new__(shbuild.Compiler)
            compiler.opts = SimpleNamespace(work=work, maxregs={})
            compiler.uam_hash = "compiler"
            with patch.object(shbuild, "read_glsl", side_effect=AssertionError("reloaded")):
                self.assertIsNotNone(compiler.reused({"key": "k", "stage": "vs"}, digest))

    def test_missing_source_does_not_reuse_cache(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root / "comp").mkdir()
            (root / "comp/k.json").write_text('{"rc": 0}')
            compiler = shbuild.Compiler.__new__(shbuild.Compiler)
            compiler.opts = SimpleNamespace(work=work)
            self.assertIsNone(compiler.reused({"key": "k", "stage": "vs"}))
            with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit):
                    shbuild.require_glsl(compiler.opts, "k")

    def test_cache_checks_stage_and_accepts_legacy_records(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            for folder in ("comp", "glsl", "dksh"):
                (root / folder).mkdir()
            data = b"shader source"
            (root / "glsl/k.glsl").write_bytes(data)
            (root / "dksh/k.dksh").write_bytes(b"compiled")
            memo = {"glsl": hashlib.sha1(data).hexdigest(), "uam": "tool", "rc": 0,
                    "stage": "vs"}
            path = root / "comp/k.json"
            path.write_text(json.dumps(memo))
            compiler = shbuild.Compiler.__new__(shbuild.Compiler)
            compiler.opts = SimpleNamespace(work=work, maxregs={})
            compiler.uam_hash = "tool"
            self.assertIsNotNone(compiler.reused({"key": "k", "stage": "vs"}))
            self.assertIsNone(compiler.reused({"key": "k", "stage": "ps"}))
            del memo["stage"]
            path.write_text(json.dumps(memo))
            self.assertIsNotNone(compiler.reused({"key": "k", "stage": "vs"}))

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

                def reused(self, job, source_hash=None):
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

                def reused(self, job, source_hash=None):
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
