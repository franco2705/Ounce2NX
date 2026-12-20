#!/usr/bin/env python3
"""Validate the basic NRO0 header before publishing a Switch homebrew binary."""
import argparse
import struct
from pathlib import Path


def validate_nro(path):
    path = Path(path)
    with path.open("rb") as stream:
        header = stream.read(0x80)
    if len(header) < 0x80 or header[0x10:0x14] != b"NRO0":
        raise ValueError("missing or truncated NRO0 header")
    declared_size = struct.unpack_from("<I", header, 0x18)[0]
    actual_size = path.stat().st_size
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
