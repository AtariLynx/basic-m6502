#!/usr/bin/env python3
"""
epyxbin.py - reader for the Epyx HandyAsm ".bin" object format.

The format (reverse engineered from HandyAsm output and the asmstrip/handyrom
behaviour) is a simple record stream:

    01 lo hi          set origin address
    12 lo hi <data>   data block of (hi<<8|lo) bytes at the current origin
    03 lo hi          run (entry) address
    00                end of file

Usage as a module:  image, run_addr, blocks = load_bin(path)
Usage as a tool:    epyxbin.py file.bin            (print block map)
                    epyxbin.py file.bin out.raw    (write contiguous raw image
                                                    from lowest to highest byte)
"""
import sys


def parse_bin(data):
    """Return (run_address or None, [(addr, bytes), ...])."""
    pos = 0
    origin = 0
    run = None
    blocks = []
    while pos < len(data):
        rec = data[pos]
        pos += 1
        if rec == 0x00:
            break
        if rec == 0x01:
            origin = data[pos] | data[pos + 1] << 8
            pos += 2
        elif rec == 0x12:
            length = data[pos] | data[pos + 1] << 8
            pos += 2
            blocks.append((origin, bytes(data[pos:pos + length])))
            origin += length
            pos += length
        elif rec == 0x03:
            run = data[pos] | data[pos + 1] << 8
            pos += 2
        else:
            raise ValueError("unknown BIN record type $%02X at offset %d" % (rec, pos - 1))
    return run, blocks


def load_bin(path, min_addr=0, max_addr=0x10000):
    """Load a .bin into a 64K bytearray.  Returns (image, run, blocks).
    Blocks outside [min_addr, max_addr) are dropped (e.g. zero page data)."""
    data = open(path, "rb").read()
    run, blocks = parse_bin(data)
    image = bytearray(0x10000)
    kept = []
    for addr, chunk in blocks:
        if addr < min_addr or addr + len(chunk) > max_addr:
            continue
        image[addr:addr + len(chunk)] = chunk
        kept.append((addr, chunk))
    return image, run, kept


def extent(blocks):
    lo = min(a for a, c in blocks)
    hi = max(a + len(c) for a, c in blocks)
    return lo, hi


def write_bin(path, blocks, run=None):
    """Write blocks back out in Epyx BIN format."""
    out = bytearray()
    for addr, chunk in blocks:
        out += bytes([0x01, addr & 0xFF, addr >> 8])
        out += bytes([0x12, len(chunk) & 0xFF, len(chunk) >> 8])
        out += chunk
    if run is not None:
        out += bytes([0x03, run & 0xFF, run >> 8])
    out.append(0x00)
    open(path, "wb").write(out)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    run, blocks = parse_bin(open(sys.argv[1], "rb").read())
    for addr, chunk in blocks:
        print("$%04X-$%04X  %5d bytes" % (addr, addr + len(chunk) - 1, len(chunk)))
    if run is not None:
        print("run address $%04X" % run)
    if len(sys.argv) > 2:
        lo, hi = extent(blocks)
        image = bytearray(hi - lo)
        for addr, chunk in blocks:
            image[addr - lo:addr - lo + len(chunk)] = chunk
        open(sys.argv[2], "wb").write(image)
        print("wrote %s ($%04X-$%04X)" % (sys.argv[2], lo, hi - 1))
