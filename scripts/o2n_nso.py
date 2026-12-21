"""Reads the runtime's NSO (build/o2n-game.nso) for the build and pack scripts:
its segments, and whether it was built with the stock uam."""

# The runtime says this when built with the stock uam (app/Makefile builds
# its upscaler shaders with external/bin/o2n-uam only when that exists).
import hashlib

STOCK_UAM_TEXT = b"built without Ounce2NX's uam"


def lz4_block(src, size, *, exact=True):
    """Decode an LZ4 block, requiring size bytes unless size is a maximum."""
    dst = bytearray()
    i, n = 0, len(src)
    if size < 0:
        raise ValueError("negative LZ4 output size")

    def extended_length(length):
        nonlocal i
        if length == 15:
            while True:
                if i >= n:
                    raise ValueError("truncated LZ4 length")
                b = src[i]
                i += 1
                length += b
                if b != 255:
                    break
        return length

    while i < n:
        tok = src[i]
        i += 1
        lit = extended_length(tok >> 4)
        if lit > n - i or lit > size - len(dst):
            raise ValueError("invalid LZ4 literals")
        dst += src[i:i + lit]
        i += lit
        if i >= n:
            break
        if n - i < 2:
            raise ValueError("truncated LZ4 offset")
        off = src[i] | src[i + 1] << 8
        i += 2
        ml = extended_length(tok & 15) + 4
        start = len(dst) - off
        if off <= 0 or start < 0 or ml > size - len(dst):
            raise ValueError("bad LZ4 offset")
        if off >= ml:
            dst += dst[start:start + ml]
        else:
            # An overlapping LZ4 match repeats the preceding offset bytes.
            # Copy in bulk to avoid a Python iteration per output byte.
            pattern = dst[start:]
            repeats, tail = divmod(ml, off)
            dst += pattern * repeats
            dst += pattern[:tail]
    if exact and len(dst) != size:
        raise ValueError("LZ4 block of the wrong size")
    return bytes(dst)


def iter_nso_file(f, header, decode=lz4_block):
    """Yield segments from an open NSO and its 0x100-byte header."""
    if len(header) < 0x100 or header[:4] != b"NSO0":
        raise ValueError("not an NSO")
    file_size = f.seek(0, 2)
    flags = int.from_bytes(header[0xc:0x10], "little")
    if flags & ~0x3f:
        raise ValueError("unknown NSO flags")
    segments = []
    for s in range(3):
        off = int.from_bytes(header[0x10 + 0x10 * s:0x14 + 0x10 * s], "little")
        size = int.from_bytes(header[0x18 + 0x10 * s:0x1c + 0x10 * s], "little")
        csize = int.from_bytes(header[0x60 + 4 * s:0x64 + 4 * s], "little")
        if csize and off < 0x100:
            raise ValueError("NSO segment overlaps the header")
        if off > file_size or csize > file_size - off:
            raise ValueError("truncated NSO segment")
        if not flags & (1 << s) and csize != size:
            raise ValueError("invalid uncompressed NSO segment size")
        segments.append((off, size, csize))
    for s, (off, size, csize) in enumerate(segments):
        f.seek(off)
        segment = f.read(csize)
        if len(segment) != csize:
            raise ValueError("truncated NSO segment")
        decoded = decode(segment, size) if flags & (1 << s) else segment
        if len(decoded) != size:
            raise ValueError("NSO segment size mismatch")
        if flags & (8 << s):
            expected = header[0xa0 + 32 * s:0xc0 + 32 * s]
            if hashlib.sha256(decoded).digest() != expected:
                raise ValueError("NSO segment %d SHA-256 mismatch" % s)
        yield decoded


def iter_nso_segments(path, decode=lz4_block):
    """Yield decoded segments without loading the entire NSO file at once."""
    with open(path, "rb") as f:
        yield from iter_nso_file(f, f.read(0x100), decode)


def nso_segments(path):
    """The text, ro and data segments of an NSO, decompressed."""
    return b"".join(iter_nso_segments(path))


def built_with_stock_uam(path):
    """Whether the runtime was built without Ounce2NX's uam.

    Validate every segment even after finding the marker.
    """
    found = False
    tail = b""
    overlap = len(STOCK_UAM_TEXT) - 1
    for segment in iter_nso_segments(path):
        found |= STOCK_UAM_TEXT in segment or STOCK_UAM_TEXT in tail + segment[:overlap]
        tail = (tail + segment[-overlap:])[-overlap:]
    return found
