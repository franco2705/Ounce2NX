"""Check bounded NPDM program-ID reads."""
import importlib.util
from pathlib import Path
import struct
import tempfile
import unittest

spec = importlib.util.spec_from_file_location(
    "pack_game", Path(__file__).resolve().parents[1] / "scripts/pack-game.py")
pack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pack)


class PackNpdmTests(unittest.TestCase):
    def test_program_id_and_truncated_aci(self):
        data = bytearray(0x98)
        data[:4] = b"META"
        struct.pack_into("<I", data, 0x70, 0x80)
        data[0x80:0x84] = b"ACI0"
        struct.pack_into("<Q", data, 0x90, 0x0100000000010000)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "main.npdm"
            path.write_bytes(data)
            self.assertEqual(pack.game_program_id(tmp), 0x0100000000010000)
            path.write_bytes(data[:-1])
            self.assertIsNone(pack.game_program_id(tmp))
            struct.pack_into("<I", data, 0x70, 0xffffffff)
            path.write_bytes(data)
            self.assertIsNone(pack.game_program_id(tmp))
