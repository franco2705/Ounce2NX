"""Verification must reject incomplete local and FTP ranges."""
import hashlib
import io
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import o2n_card as card


class FakeConnection:
    def __init__(self, data):
        self.data = io.BytesIO(data)
        self.closed = False

    def recv(self, n):
        return self.data.read(n)

    def close(self):
        self.closed = True


class FakeFtp:
    def __init__(self, data):
        self.conn = FakeConnection(data)
        self.finished = False

    def transfercmd(self, command, rest):
        return self.conn

    def voidresp(self):
        self.finished = True


class CardHashTests(unittest.TestCase):
    def test_local_ranges(self):
        data = io.BytesIO(b"abcdef")
        self.assertEqual(card.file_sha256(data, 2, 3), hashlib.sha256(b"cde").hexdigest())
        with self.assertRaises(card.CardError):
            card.file_sha256(data, 4, 3)
        with self.assertRaises(card.CardError):
            card.file_sha256(data, 0, -1)

    def test_ftp_short_read(self):
        client = card.FtpCard.__new__(card.FtpCard)
        client.ftp = FakeFtp(b"abc")
        with self.assertRaises(card.CardError):
            client.range_sha256("/file", 0, 4)
        self.assertTrue(client.ftp.conn.closed)
        self.assertTrue(client.ftp.finished)

    def test_ftp_complete_range(self):
        client = card.FtpCard.__new__(card.FtpCard)
        client.ftp = FakeFtp(b"abcdef")
        self.assertEqual(client.range_sha256("/file", 0, 3), hashlib.sha256(b"abc").hexdigest())


if __name__ == "__main__":
    unittest.main()
