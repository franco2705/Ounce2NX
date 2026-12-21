"""Exercise the cave assembler's ELF reader with synthetic objects."""
import importlib.util
from pathlib import Path
import struct
import unittest

spec = importlib.util.spec_from_file_location(
    "o2n_cave", Path(__file__).resolve().parents[1] / "scripts/o2n_cave.py")
cave = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cave)


def object_file():
    names = b"\0.text\0.shstrtab\0.strtab\0.symtab\0.rela.text\0"
    obj = bytearray(0x40)
    obj[:6] = b"\x7fELF\x02\x01"
    sections = [(0,) * 10]

    def section(name, typ, data, link=0, info=0, entsize=0):
        off = len(obj)
        obj.extend(data)
        sections.append((names.index(name + b"\0"), typ, 0, 0, off, len(data),
                         link, info, 1, entsize))

    section(b".text", 1, bytes(4))
    section(b".shstrtab", 3, names)
    section(b".strtab", 3, b"\0main_1234\0")
    section(b".symtab", 2, bytes(24) + struct.pack("<IBBHQQ", 1, 0, 0, 0, 0, 0),
            link=3, entsize=24)
    section(b".rela.text", 4, struct.pack("<QQq", 0, (1 << 32) | 282, 0),
            link=4, info=1, entsize=24)
    shoff = len(obj)
    for sec in sections:
        obj.extend(struct.pack("<IIQQQQIIQQ", *sec))
    struct.pack_into("<Q", obj, 0x28, shoff)
    struct.pack_into("<HHH", obj, 0x3a, 64, len(sections), 2)
    return obj, shoff


class CaveElfTests(unittest.TestCase):
    def test_valid_object(self):
        obj, _ = object_file()
        code, labels, relocs = cave.elf_parts(obj)
        self.assertEqual(code, bytes(4))
        self.assertEqual(labels, {})
        self.assertEqual(relocs, [(0, 282, "main_1234", 0, 0)])

    def test_truncated_headers(self):
        obj, _ = object_file()
        for bad in (b"", obj[:8], obj[:-1]):
            with self.subTest(size=len(bad)), self.assertRaises(cave.Fail):
                cave.elf_parts(bad)

    def test_invalid_relocation_offset(self):
        obj, shoff = object_file()
        rela_off = struct.unpack_from("<Q", obj, shoff + 5 * 64 + 24)[0]
        struct.pack_into("<Q", obj, rela_off, 4)
        with self.assertRaises(cave.Fail):
            cave.elf_parts(obj)

    def test_invalid_string_offset(self):
        obj, shoff = object_file()
        struct.pack_into("<I", obj, shoff + 64, 0xffffffff)
        with self.assertRaises(cave.Fail):
            cave.elf_parts(obj)
