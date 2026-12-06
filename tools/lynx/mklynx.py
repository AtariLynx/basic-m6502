#!/usr/bin/env python3
"""
mklynx.py - post-assembly steps for the BASIC cartridge.

  mklynx.py strip  basic.bin basic_lynx.bin
        Drop the page zero records from the HandyAsm output.  BASIC's ROM
        configuration rebuilds page zero in INIT; the cartridge loader can
        only load one contiguous block, which must start at $0400.

  mklynx.py bs93   basic_lynx.bin basic.o
        Wrap the loadable image in a BS93 homebrew header (as produced by the
        BLL tools) for emulators: 80 08 <addr hi lo> <size hi lo> 'BS93'.

  mklynx.py romdir basic.rom bootdir/
        Generate romsize.i, romdir.i and checkstring.src for boot/boot.src
        from an unencrypted HandyROM image (the job of buildchk).

  mklynx.py encrypt basic.rom boot.bin boot2.bin basic_enc.rom
        Encrypt the two boot block frames with the Epyx private key and write
        them over the start of the ROM image (premod/realbig/postmod/buildrom).

  mklynx.py lnx    basic_enc.rom basic.lnx [title] [manufacturer]
        Prepend the 64 byte Handy/.lnx cartridge header.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import epyxbin          # noqa: E402
import lynxcrypt        # noqa: E402

LOAD_ADDRESS = 0x0400


def cmd_strip(src, dst):
    run, blocks = epyxbin.parse_bin(open(src, "rb").read())
    kept = [(a, c) for a, c in blocks if a >= LOAD_ADDRESS]
    dropped = [(a, c) for a, c in blocks if a < LOAD_ADDRESS]
    lo, hi = epyxbin.extent(kept)
    if lo != LOAD_ADDRESS:
        raise SystemExit("first loadable byte is $%04X, expected $%04X" % (lo, LOAD_ADDRESS))
    # merge into one contiguous block so the cartridge directory has one entry
    image = bytearray(hi - lo)
    for a, c in kept:
        image[a - lo:a - lo + len(c)] = c
    epyxbin.write_bin(dst, [(lo, bytes(image))], run)
    print("%s: $%04X-$%04X (%d bytes), dropped %d page zero bytes" %
          (dst, lo, hi - 1, hi - lo, sum(len(c) for a, c in dropped)))


def cmd_bs93(src, dst):
    run, blocks = epyxbin.parse_bin(open(src, "rb").read())
    lo, hi = epyxbin.extent(blocks)
    image = bytearray(hi - lo)
    for a, c in blocks:
        image[a - lo:a - lo + len(c)] = c
    hdr = bytes([0x80, 0x08]) + struct.pack(">HH", lo, len(image)) + b"BS93"
    open(dst, "wb").write(hdr + image)
    print("%s: BS93 image, load/run $%04X, %d bytes" % (dst, lo, len(image)))


def cmd_romdir(rom, outdir):
    image = open(rom, "rb").read()
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "romsize.i"), "w", newline="\n") as f:
        f.write("* ROMSIZE (%dK) is defined in cartdefs.i\n" % (len(image) // 1024))
    with open(os.path.join(outdir, "romdir.i"), "w", newline="\n") as f:
        f.write(lynxcrypt.romdir_equates(image))
    cs = lynxcrypt.checkstring(image)
    with open(os.path.join(outdir, "checkstring.src"), "w", newline="\n") as f:
        f.write("\t.HS %s\n\n" % cs.hex())
    print("%s: directory at %d, checkstring %s" % (rom, lynxcrypt.find_directory(image), cs.hex()))


def raw_from_bin(path):
    run, blocks = epyxbin.parse_bin(open(path, "rb").read())
    lo, hi = epyxbin.extent(blocks)
    image = bytearray(hi - lo)
    for a, c in blocks:
        image[a - lo:a - lo + len(c)] = c
    return bytes(image)


def cmd_encrypt(rom, boot1, boot2, out):
    image = open(rom, "rb").read()
    f1 = lynxcrypt.encrypt_frame(raw_from_bin(boot1))
    f2 = lynxcrypt.encrypt_frame(raw_from_bin(boot2))
    assert lynxcrypt.decrypt_frame(f1) == raw_from_bin(boot1)
    assert lynxcrypt.decrypt_frame(f2) == raw_from_bin(boot2)
    header = f1 + f2
    if len(header) > lynxcrypt.find_directory(image):
        raise SystemExit("encrypted boot block (%d bytes) overlaps the directory" % len(header))
    open(out, "wb").write(lynxcrypt.buildrom(image, f1, f2))
    print("%s: boot block %d+%d bytes encrypted" % (out, len(f1), len(f2)))


def cmd_lnx(rom, out, title="Microsoft BASIC", manufacturer="Microsoft/Lynx"):
    image = open(rom, "rb").read()
    page = len(image) // 256
    hdr = b"LYNX" + struct.pack("<HHH", page, 0, 1)
    hdr += title.encode("latin-1")[:31].ljust(32, b"\0")
    hdr += manufacturer.encode("latin-1")[:15].ljust(16, b"\0")
    # rotation, AUDIN, EEPROM, 2 spare, SD API.  EEPROM $40 (bit 6, "SD")
    # with SD API 0 (GameDrive) enables the GameDrive's file commands
    # (LOAD/SAVE to /BASIC.TAP); no EEPROM chip (bits 0-2 = 0).
    hdr += bytes([0, 0, 0x40, 0, 0, 0])
    assert len(hdr) == 64
    open(out, "wb").write(hdr + image)
    print("%s: %d bytes" % (out, 64 + len(image)))


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    cmd, args = sys.argv[1], sys.argv[2:]
    {"strip": cmd_strip, "bs93": cmd_bs93, "romdir": cmd_romdir,
     "encrypt": cmd_encrypt, "lnx": cmd_lnx}[cmd](*args)


if __name__ == "__main__":
    main()
