#!/usr/bin/env python3
"""
mklynx.py - prepend the 64 byte Handy/.lnx cartridge header to a ROM image.

  mklynx.py basic.lyx basic.lnx [title] [manufacturer]
"""
import struct
import sys


def main():
    if not 3 <= len(sys.argv) <= 5:
        raise SystemExit(__doc__)
    write_lnx(*sys.argv[1:])


def write_lnx(rom, out, title="Microsoft BASIC", manufacturer="Microsoft/Atari"):
    image = open(rom, "rb").read()
    page = len(image) // 256
    hdr = b"LYNX" + struct.pack("<HHH", page, 0, 1)
    hdr += title.encode("latin-1")[:31].ljust(32, b"\0")
    hdr += manufacturer.encode("latin-1")[:15].ljust(16, b"\0")
    hdr += bytes(6)                       # rotation, AUDIN, EEPROM, 2 spare, SD API
    assert len(hdr) == 64
    open(out, "wb").write(hdr + image)
    print("%s: %d bytes" % (out, 64 + len(image)))


if __name__ == "__main__":
    main()
