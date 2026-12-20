"""Unsupported GLSL literals must leave geometry shaders unfolded."""
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/shaders"))
import o2n_gsfold as gsfold


class LiteralTests(unittest.TestCase):
    def test_float_and_integer_literals(self):
        self.assertEqual(gsfold.number("0xFFu"), (("const", 255), "uint"))
        bits = struct.unpack("<I", struct.pack("<f", 1.5))[0]
        self.assertEqual(gsfold.number("1.5f"), (("const", bits), "float"))

    def test_unrepresentable_float_is_a_no_recipe(self):
        for literal in ("1e39", "1e9999"):
            with self.subTest(literal=literal):
                with self.assertRaises(gsfold.NoRecipe):
                    gsfold.number(literal)


if __name__ == "__main__":
    unittest.main()
