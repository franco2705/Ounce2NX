#!/usr/bin/env python3
"""Validate the basic NRO0 header before publishing a Switch homebrew binary."""
import argparse
import os
import stat
import struct
from pathlib import Path


def validate_nro(path):
    path = Path(path)
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NONBLOCK", 0)
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(path, flags)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("NRO must be a regular file")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            header = stream.read(0x80)
        actual_size = info.st_size
    finally:
        os.close(fd)
    if len(header) < 0x80 or header[0x10:0x14] != b"NRO0":
        raise ValueError("missing or truncated NRO0 header")
    declared_size = struct.unpack_from("<I", header, 0x18)[0]
    if declared_size < 0x80 or declared_size > actual_size:
        raise ValueError(
            f"invalid NRO image size: header={declared_size}, file={actual_size}"
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("nro", type=Path)
    args = parser.parse_args()
    try:
        validate_nro(args.nro)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"validate-nro: {exc}\n")


if __name__ == "__main__":
    main()
