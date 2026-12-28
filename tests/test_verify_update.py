import struct
import sys
import unittest
import zlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from verify_update import verify, TITLE

def package(payload, *, major=1, minor=11):
    return TITLE + struct.pack("<HHII", major, minor, len(payload), zlib.crc32(payload) & 0xffffffff) + payload

class UpdateTests(unittest.TestCase):
    def test_valid_and_padding(self):
        raw = struct.pack("<II", 0x24050000, 0x08020009) + b"\x01\x02\x03\x04"
        padded = raw + b"\xff" * (32-len(raw))
        self.assertEqual(verify(package(padded), raw)["payload_bytes"], 32)
    def test_corrupt_crc(self):
        valid = package(struct.pack("<II", 0x24050000, 0x08020009) + bytes(24))
        with self.assertRaises(ValueError):
            verify(valid[:-1] + b"\xff")
    def test_invalid_vector_version_and_raw(self):
        good = struct.pack("<II", 0x24050000, 0x08020009) + bytes(24)
        bad = struct.pack("<II", 0x24050000, 0x08000009) + bytes(24)
        for image, raw in [(package(bad), None), (package(good, minor=10), None), (package(good), good[:-1]+b"\xff")]:
            with self.subTest(image=image), self.assertRaises(ValueError):
                verify(image, raw)

if __name__ == "__main__":
    unittest.main()
