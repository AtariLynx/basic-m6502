#!/usr/bin/env python3
"""
sym2txt.py - convert a HandyAsm symbol file (+S option) to text.

HandyAsm writes a binary table of records: zero terminated symbol name
followed by a little-endian 16 bit value.  The output uses the lyxass style
"NAME EQU $ADDR" lines that Gearlynx loads automatically when the file sits
next to the ROM with the same base name.

    sym2txt.py build/handy/basic.sym build/basic.sym
"""
import sys


def parse(data):
    pos = 0
    out = []
    while pos < len(data):
        end = data.find(b"\0", pos)
        if end < 0 or end + 2 >= len(data) or end == pos:
            break                       # trailing terminator / padding
        name = data[pos:end].decode("latin-1")
        value = data[end + 1] | data[end + 2] << 8
        out.append((name, value))
        pos = end + 3
    return out


def main():
    syms = parse(open(sys.argv[1], "rb").read())
    syms.sort(key=lambda s: (s[1], s[0]))
    with open(sys.argv[2], "w", newline="\n") as f:
        for name, value in syms:
            f.write("%s EQU $%04X\n" % (name, value))
    print("wrote %s (%d symbols)" % (sys.argv[2], len(syms)))


if __name__ == "__main__":
    main()
