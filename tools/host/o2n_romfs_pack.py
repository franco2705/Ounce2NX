#!/usr/bin/env python3
"""Packs a dump's RomFS folder for the SD card: an index and the file data in
a few parts (include/o2n/romfs.h, "A packed RomFS"). A RomFS of tens of
thousands of files goes to the card as a few big files, which copies far
faster than the files one by one (over USB each file costs several
requests), and the runtime reads its index at boot instead of walking every
folder on the card. scripts/sdftp.py push-romfs packs on its own when a
RomFS has more files than a RomFS folder on the card can hold, or with
--pack.

  o2n_romfs_pack.py <romfs folder> <out folder>

<out folder> gets the index ("index") and the parts ("0", "1", ...), each
below 4 GiB (FAT32), the files' data one after the other at 16-byte aligned
offsets, a file crossing from one part into the next where it falls; and
.o2n-pack.json, the record of the folder it was made from (each file's path,
size and date): a run over an unchanged folder writes nothing. Every part is
written as <name>.o2n-part and renamed when complete, the index last, so a
pack that stopped part way has no index and is never taken for a whole one.
The pack is a copy of the dump: game data, keep it outside the tree.
Exits 0 when done, 1 on an error, 2 on wrong usage."""

import hashlib
import json
import os
import struct
import sys

MAGIC = b"O2NRPAK1"       # O2N_ROMFS_PACK_MAGIC
DIR_FLAG = 1              # O2N_ROMFS_PACK_DIR
MAX_ENTRIES = 1 << 20     # O2N_ROMFS_PACK_MAX_ENTRIES
PART_MAX = 64             # O2N_ROMFS_PART_MAX
PART_SIZE = 0xFFFF0000    # the parts' size (as sdftp.py's parts of big files), the last shorter
PATH_MAX = 0x300          # O2N_ROMFS_PATH_MAX: a path is shorter
ALIGN = 16
INDEX = "index"           # O2N_ROMFS_PACK_INDEX
RECORD = ".o2n-pack.json"
CHUNK = 8 << 20


class Error(Exception):
    pass


def tree(src, skip=()):
    """The files and empty folders of src in the runtime's order: [(path
    relative to src, size, date in ns, is a folder)]; files named in skip
    left out (a folder with nothing else counts as empty)."""
    def walk_error(exc):
        raise Error("cannot read %s: %s" % (exc.filename or src, exc)) from exc

    out = []
    for dirpath, dirs, names in os.walk(src, onerror=walk_error):
        dirs.sort()
        for name in dirs:
            path = os.path.join(dirpath, name)
            if os.path.islink(path):
                raise Error("directory link would be omitted from the pack: %s" % path)
        names = [n for n in names if n not in skip]
        rel_dir = os.path.relpath(dirpath, src).replace(os.sep, "/")
        if not dirs and not names and rel_dir != ".":
            st = os.stat(dirpath)
            out.append((rel_dir, 0, st.st_mtime_ns, True))
        for n in sorted(names):
            path = os.path.join(dirpath, n)
            st = os.stat(path)
            rel = os.path.relpath(path, src).replace(os.sep, "/")
            out.append((rel, st.st_size, st.st_mtime_ns, False))
    out.sort(key=lambda e: e[0])
    for rel, _, _, _ in out:
        if len(rel.encode("utf-8")) >= PATH_MAX:
            raise Error("%s: the path is %d bytes, a RomFS path at most %d" %
                        (rel, len(rel.encode("utf-8")), PATH_MAX - 1))
    if len(out) > MAX_ENTRIES:
        raise Error("%d files and folders, a packed RomFS holds at most %d" %
                    (len(out), MAX_ENTRIES))
    return out


def digest(entries):
    h = hashlib.sha256()
    for rel, size, mtime, is_dir in entries:
        h.update(("%s\0%d\0%d\0%d\n" % (rel, size, mtime, is_dir)).encode("utf-8"))
    return h.hexdigest()


def layout(entries):
    """(offset of each entry in the data, the data's size, the parts' sizes)."""
    offs, at = [], 0
    for _, size, _, is_dir in entries:
        if size < 0:
            raise Error("negative RomFS entry size")
        if is_dir:
            offs.append(0)
            continue
        at = (at + ALIGN - 1) // ALIGN * ALIGN
        offs.append(at)
        at += size
    total = max(at, ALIGN)  # at least one part, and parts are never empty
    # Reject oversized inputs before constructing a potentially enormous list.
    parts = (total + PART_SIZE - 1) // PART_SIZE
    if parts > PART_MAX:
        raise Error("%d parts of data, the runtime reads at most %d" % (parts, PART_MAX))
    sizes = [min(PART_SIZE, total - k) for k in range(0, total, PART_SIZE)]
    return offs, total, sizes


def index_chunks(entries, offs, total, sizes):
    """Encode the index in bounded chunks, preserving absolute alignment."""
    buf = bytearray(MAGIC + struct.pack("<IIQ", len(entries), len(sizes), total))
    for size in sizes:
        buf += struct.pack("<Q", size)
    at = len(buf)
    for (rel, size, _, is_dir), off in zip(entries, offs):
        padding = -at % 8
        buf += bytes(padding)
        name = rel.encode("utf-8")
        buf += struct.pack("<QQHH", off, 0 if is_dir else size,
                           DIR_FLAG if is_dir else 0, len(name))
        buf += name
        at += padding + 20 + len(name)
        if len(buf) >= 1 << 16:
            yield bytes(buf)
            buf.clear()
    if buf:
        yield bytes(buf)


def index_bytes(entries, offs, total, sizes):
    """Return the complete encoded index for callers that need bytes."""
    return b"".join(index_chunks(entries, offs, total, sizes))


def up_to_date(out, entries, offs, total, sizes):
    try:
        with open(os.path.join(out, RECORD)) as f:
            rec = json.load(f)
    except (OSError, ValueError):
        return False
    if not isinstance(rec, dict) or rec.get("tree") != digest(entries) or rec.get("parts") != sizes:
        return False
    # A present index may still be truncated or contain stale entries.
    # Compare against the expected index before reusing the data parts.
    try:
        with open(os.path.join(out, INDEX), "rb") as f:
            for chunk in index_chunks(entries, offs, total, sizes):
                if f.read(len(chunk)) != chunk:
                    return False
            if f.read(1):
                return False
    except OSError:
        return False
    return all(os.path.getsize(os.path.join(out, str(k))) == s if os.path.isfile(
        os.path.join(out, str(k))) else False for k, s in enumerate(sizes))


def build(src, out, log=print, skip=()):
    """Packs src (without the files named in skip) into out unless out holds
    a pack of the same tree. Returns (part sizes, written: whether anything
    was written)."""
    if not os.path.isdir(src):
        raise Error("%s is not a folder" % src)
    # Writing into the input tree would make the output part of the next
    # scan, and removing an old index could destroy an input file.
    source = os.path.realpath(src)
    destination = os.path.realpath(out)
    try:
        inside = os.path.commonpath((source, destination)) == source
    except ValueError:  # Different Windows drives.
        inside = False
    if inside:
        raise Error("the output folder must be outside the source folder")
    entries = tree(src, skip)
    offs, total, sizes = layout(entries)
    if up_to_date(out, entries, offs, total, sizes):
        return sizes, False
    os.makedirs(out, exist_ok=True)
    # The index goes first, so no stale index stays beside new parts.
    for n in (INDEX, RECORD):
        try:
            os.unlink(os.path.join(out, n))
        except FileNotFoundError:
            pass
    files = ((os.path.join(src, rel), size, off)
             for (rel, size, _, is_dir), off in zip(entries, offs) if not is_dir)
    file_count = sum(not is_dir for _, _, _, is_dir in entries)
    log("romfs pack: %d files, %.2f GiB -> %s (%d part%s)" %
        (file_count, total / (1 << 30), out, len(sizes), "" if len(sizes) == 1 else "s"))
    current = next(files, None)
    left = 0
    src_f = None
    pos = 0
    try:
        for k, part_size in enumerate(sizes):
            tmp = os.path.join(out, "%d.o2n-part" % k)
            end = pos + part_size
            with open(tmp, "wb") as dst:
                while pos < end:
                    if src_f is None and current is not None and current[2] <= pos:
                        src_f = open(current[0], "rb")
                        left = current[1]
                    if src_f is not None:
                        n = min(left, end - pos, CHUNK)
                        buf = src_f.read(n)
                        if len(buf) != n:
                            raise Error("%s changed while it was packed" % current[0])
                        dst.write(buf)
                        pos += n
                        left -= n
                        if left == 0:
                            src_f.close()
                            src_f = None
                            current = next(files, None)
                        continue
                    gap = (current[2] if current is not None else total) - pos
                    n = min(gap, end - pos)
                    dst.write(bytes(n))
                    pos += n
            os.replace(tmp, os.path.join(out, str(k)))
            log("romfs pack: part %d done (%d of %d)" % (k, k + 1, len(sizes)))
    finally:
        if src_f is not None:
            src_f.close()
    for name in os.listdir(out):
        if name.isdigit() and int(name) >= len(sizes):
            os.unlink(os.path.join(out, name))  # a part of an earlier, larger pack
    tmp = os.path.join(out, INDEX + ".o2n-part")
    with open(tmp, "wb") as f:
        for chunk in index_chunks(entries, offs, total, sizes):
            f.write(chunk)
    os.replace(tmp, os.path.join(out, INDEX))
    with open(os.path.join(out, RECORD), "w") as f:
        json.dump({"source": os.path.abspath(src), "tree": digest(entries), "parts": sizes}, f)
    return sizes, True


def read_index(path):
    """Read an index incrementally, rejecting damaged or trailing data."""
    with open(path, "rb") as f:
        header = f.read(0x18)
        if len(header) < 0x18 or header[:8] != MAGIC:
            raise Error("%s: not a packed RomFS index" % path)
        count, nparts, total = struct.unpack_from("<IIQ", header, 8)
        if not 0 < nparts <= PART_MAX or count > MAX_ENTRIES:
            raise Error("%s: bad counts" % path)
        parts = f.read(8 * nparts)
        if len(parts) != 8 * nparts:
            raise Error("%s: bad counts" % path)
        sizes = list(struct.unpack("<%dQ" % nparts, parts))
        if sum(sizes) != total or any(not 0 < s < 1 << 32 for s in sizes):
            raise Error("%s: the part sizes do not add up" % path)
        at, out = 0x18 + 8 * nparts, []
        for i in range(count):
            padding = -at % 8
            f.read(padding)
            entry = f.read(20)
            if len(entry) != 20:
                raise Error("%s: entry %d is cut short" % (path, i))
            off, size, flags, n = struct.unpack("<QQHH", entry)
            if n >= PATH_MAX:
                raise Error("%s: entry %d has a bad path length" % (path, i))
            name = f.read(n)
            if len(name) != n:
                raise Error("%s: entry %d has a bad path length" % (path, i))
            try:
                rel = name.decode("utf-8")
            except UnicodeDecodeError as e:
                raise Error("%s: entry %d has an invalid UTF-8 path" % (path, i)) from e
            is_dir = bool(flags & DIR_FLAG)
            if (flags & ~DIR_FLAG or "\0" in rel or
                    any(part in ("", ".", "..") for part in rel.split("/")) or
                    (is_dir and (off or size)) or (not is_dir and off + size > total)):
                raise Error("%s: entry %d is damaged" % (path, i))
            out.append((rel, off, size, is_dir))
            at += padding + 20 + n
        if f.read(1):
            raise Error("%s: bytes after the last entry" % path)
    return sizes, out


def main(argv):
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        sizes, written = build(argv[0], argv[1])
    except (Error, OSError) as e:
        print("o2n_romfs_pack: error: %s" % e, file=sys.stderr)
        return 1
    if not written:
        print("romfs pack: %s is up to date (%d part%s)" %
              (argv[1], len(sizes), "" if len(sizes) == 1 else "s"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
