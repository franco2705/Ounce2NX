"""Bounded-memory hashing for local build and transfer files."""

import hashlib


def sha256_file(path):
    """Return the SHA-256 hex digest of a file. Propagate file errors."""
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()
