"""Regression tests for following large or malformed job logs."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class EngineWatchTests(unittest.TestCase):
    def test_drains_chunks_and_handles_non_object_records(self):
        spec = importlib.util.spec_from_file_location("o2n_watch_test", ROOT / "tools/engine/o2n_engine.py")
        engine = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(engine)
        records = [{"t": "log", "text": "é" * 1000} for _ in range(60)]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / engine.JOB_LOG
            path.write_bytes(b"".join((json.dumps(r, ensure_ascii=False) + "\n").encode()
                                      for r in records) + b"null\n[]\ninvalid\n")
            with patch.object(engine, "profile_dir"), patch.object(engine, "pin_version"), \
                 patch.object(engine, "job_version"), patch.object(engine, "job_dir", return_value=tmp), \
                 patch.object(engine, "read_job", return_value={"state": "done"}), \
                 patch.object(engine, "job_running", return_value=False), \
                 patch.object(engine, "emit") as emit, patch.object(engine.time, "sleep") as sleep:
                self.assertEqual(engine.cmd_job_watch(["folder"])["job"]["state"], "done")
            self.assertEqual(emit.call_count, len(records) + 3)
            self.assertEqual(emit.call_args_list[0].kwargs["text"], records[0]["text"])
            self.assertEqual(emit.call_args_list[-3].kwargs["text"], "null")
            self.assertEqual(sleep.call_count, 1)


if __name__ == "__main__":
    unittest.main()
