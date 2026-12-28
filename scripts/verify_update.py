#!/usr/bin/env python3
"""Independent verification of Randomwaves Drumboy Pro V1.11 SD update packages."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import zlib

TITLE = b"RW_DRUMBOY_PRO_FIRMWARE "
APP_START = 0x08020000
MAX_PAYLOAD = 917440

def verify(package: bytes, raw: bytes | None = None) -> dict:
    if len(package) < 44 or package[:24] != TITLE:
        raise ValueError("Invalid firmware package header")
    major, minor, length, crc = struct.unpack_from("<HHII", package, 24)
    payload = package[36:]
    if (major, minor) != (1, 11):
        raise ValueError("Unexpected firmware version; only V1.11 is accepted here")
    if length != len(payload) or not 8 <= length <= MAX_PAYLOAD or length % 32:
        raise ValueError("Invalid flash-padded payload length")
    if zlib.crc32(payload) & 0xffffffff != crc:
        raise ValueError("CRC-32 mismatch")
    sp, reset = struct.unpack_from("<II", payload)
    if not ((0x20000000 < sp <= 0x20020000) or (0x24000000 < sp <= 0x24050000)):
        raise ValueError("Stack pointer is outside application RAM")
    if not (reset & 1 and APP_START < reset < APP_START + length):
        raise ValueError("Reset vector is outside application flash or not Thumb")
    if raw is not None:
        if len(raw) < 8 or not APP_START < reset < APP_START + len(raw):
            raise ValueError("Reset vector is outside the unpadded application")
        expected = raw + b"\xff" * ((-len(raw)) % 32)
        if payload != expected:
            raise ValueError("Package payload does not match application binary plus erased-flash padding")
    return {
        "version": f"{major}.{minor:02d}",
        "payload_bytes": length,
        "package_bytes": len(package),
        "payload_crc32": f"{crc:08x}",
        "stack_pointer": f"0x{sp:08x}",
        "reset_vector": f"0x{reset:08x}",
        "application_address": f"0x{APP_START:08x}",
        "sha256": hashlib.sha256(package).hexdigest(),
    }

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("package", type=Path)
    p.add_argument("--raw", type=Path)
    p.add_argument("--report", type=Path)
    a = p.parse_args()
    result = verify(a.package.read_bytes(), a.raw.read_bytes() if a.raw else None)
    report = json.dumps(result, indent=2)
    print(report)
    if a.report:
        a.report.write_text(report + "\n", encoding="utf-8")

if __name__ == "__main__":
    main()
