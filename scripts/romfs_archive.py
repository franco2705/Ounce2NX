#!/usr/bin/env python3
"""Make a verified compressed BACKUP of RomFS. The ZIP is not playable RomFS."""
import argparse
import hashlib
import os
import shutil
import stat
from pathlib import Path
import zipfile

def sha256(stream):
    h = hashlib.sha256()
    while True:
        block = stream.read(1024 * 1024)
        if not block:
            break
        h.update(block)
    return h.digest()

def open_regular_file(path):
    """Open a regular file without following final symlinks where supported."""
    flags = (os.O_RDONLY | getattr(os, "O_BINARY", 0) |
             getattr(os, "O_NONBLOCK", 0))
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(path, flags)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise IOError("Not a regular RomFS file: " + str(path))
        return os.fdopen(fd, "rb")
    except BaseException:
        # Cleanup must not mask the original validation/opening failure.
        try:
            os.close(fd)
        except OSError:
            pass
        raise


def compress_romfs(source, output):
    source, output = Path(source), Path(output)
    if source.is_symlink():
        raise ValueError("Symlinked RomFS root is not supported")
    if output.is_symlink():
        raise ValueError("Symlinked output path is not supported")
    source, output = source.resolve(), output.resolve()
    if not source.is_dir() or source == output or source in output.parents:
        raise ValueError("RomFS must exist and archive must be outside RomFS")
    if output.exists():
        raise FileExistsError(output)
    # Walk each directory once. os.walk provides immediate child names,
    # avoiding a second directory scan to identify empty leaf directories.
    files, empty_dirs = [], []
    def fail_on_walk_error(error):
        raise error

    for directory, dirs, names in os.walk(
        source, followlinks=False, onerror=fail_on_walk_error
    ):
        parent = Path(directory)
        for name in dirs:
            p = parent / name
            mode = p.lstat().st_mode
            if stat.S_ISLNK(mode):
                raise ValueError("Symlinks are not supported")
            if not stat.S_ISDIR(mode):
                raise ValueError("RomFS directory changed during traversal: " + str(p))
        for name in names:
            p = parent / name
            mode = p.lstat().st_mode
            if stat.S_ISLNK(mode):
                raise ValueError("Symlinks are not supported")
            if not stat.S_ISREG(mode):
                raise ValueError("Non-regular RomFS entry is not supported: " + str(p))
            files.append(p)
        if not dirs and not names and parent != source:
            empty_dirs.append(parent)
    files.sort()
    empty_dirs.sort()
    if not files:
        raise ValueError("RomFS is empty")
    output.parent.mkdir(parents=True, exist_ok=True)
    created = False
    compressed_identity = {}
    try:
        with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED,
                             compresslevel=6, allowZip64=True) as archive:
            created = True
            for p in files:
                # Open without following a last-component symlink. Recheck
                # inode identity after opening to detect replacements between
                # traversal and compression.
                observed = p.lstat()
                if not stat.S_ISREG(observed.st_mode):
                    raise IOError("RomFS source replaced before compression: " + str(p))
                with open_regular_file(p) as original:
                    opened = os.fstat(original.fileno())
                    if not stat.S_ISREG(opened.st_mode) or (
                        opened.st_dev, opened.st_ino
                    ) != (observed.st_dev, observed.st_ino):
                        raise IOError("RomFS source replaced before compression: " + str(p))
                    with archive.open(p.relative_to(source).as_posix(), "w", force_zip64=True) as member:
                        shutil.copyfileobj(original, member, length=1024 * 1024)
                    finished = os.fstat(original.fileno())
                    current = p.lstat()
                    if not stat.S_ISREG(current.st_mode) or (
                        current.st_dev, current.st_ino
                    ) != (opened.st_dev, opened.st_ino):
                        raise IOError("RomFS source replaced during compression: " + str(p))
                    if (opened.st_size, opened.st_mtime_ns, opened.st_ctime_ns) != (
                        finished.st_size, finished.st_mtime_ns, finished.st_ctime_ns
                    ):
                        raise IOError("RomFS source changed during compression: " + str(p))
                    compressed_identity[p] = (
                        finished.st_dev, finished.st_ino, finished.st_size,
                        finished.st_mtime_ns, finished.st_ctime_ns
                    )
            for p in empty_dirs:
                archive.writestr(p.relative_to(source).as_posix() + "/", b"")
        with zipfile.ZipFile(output) as archive:
            # Reading each member fully below already verifies its ZIP CRC.
            # Avoid testzip(), which would decompress the whole archive twice.
            # ZipFile already indexes members by name. Avoid duplicating
            # that index in a potentially large set of RomFS paths.
            for p in empty_dirs:
                name = p.relative_to(source).as_posix() + "/"
                try:
                    info = archive.getinfo(name)
                except KeyError as exc:
                    raise IOError("Empty directory verification failed: " + name) from exc
                if info.file_size != 0 or archive.read(info) != b"":
                    raise IOError("Empty directory verification failed: " + name)
            for p in files:
                name = p.relative_to(source).as_posix()
                # A changed source or truncated archive can be rejected before
                # reading and hashing the entire member.
                with open_regular_file(p) as original, archive.open(name) as compressed:
                    before = os.fstat(original.fileno())
                    current = p.lstat()
                    if not stat.S_ISREG(before.st_mode) or not stat.S_ISREG(current.st_mode) or (
                        before.st_dev, before.st_ino
                    ) != (current.st_dev, current.st_ino) or (
                        before.st_dev, before.st_ino
                    ) != compressed_identity[p][:2]:
                        raise IOError("RomFS source replaced during verification: " + str(p))
                    if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
                        compressed_identity[p][2:]
                    ):
                        raise IOError("RomFS source changed between compression and verification: " + str(p))
                    if archive.getinfo(name).file_size != before.st_size:
                        raise IOError("Size verification failed: " + str(p))
                    original_digest = sha256(original)
                    after = os.fstat(original.fileno())
                    if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
                        after.st_size, after.st_mtime_ns, after.st_ctime_ns
                    ):
                        raise IOError("RomFS source changed during verification: " + str(p))
                    compressed_digest = sha256(compressed)
                    final = os.fstat(original.fileno())
                    # A rename can change the old inode's ctime too. Check
                    # path identity first to distinguish replacement from edits.
                    current = p.lstat()
                    if not stat.S_ISREG(current.st_mode):
                        raise IOError("RomFS source replaced during verification: " + str(p))
                    if (final.st_dev, final.st_ino) != (current.st_dev, current.st_ino):
                        raise IOError("RomFS source replaced during verification: " + str(p))
                    if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
                        final.st_size, final.st_mtime_ns, final.st_ctime_ns
                    ):
                        raise IOError("RomFS source changed during verification: " + str(p))
                    if original_digest != compressed_digest:
                        raise IOError("SHA-256 verification failed: " + str(p))
    except BaseException:
        if created:
            output.unlink(missing_ok=True)
        raise
    return len(files), output.stat().st_size

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("romfs")
    parser.add_argument("output")
    args = parser.parse_args()
    count, size = compress_romfs(args.romfs, args.output)
    print("Verified", count, "files; archive bytes:", size)
    print("Backup only: NEVER replace live RomFS with this ZIP.")

if __name__ == "__main__":
    main()
