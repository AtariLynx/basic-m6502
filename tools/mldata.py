#!/usr/bin/env python3
"""
mldata.py - put assembled machine code into the DATA lines of a BASIC listing.

    mldata.py GAME.bas CODE.bin

CODE.bin is HandyAsm output.  The DATA lines that follow the line "nnn REM
MACHINE CODE..." in GAME.bas are replaced, numbered from nnn+1.  For each block
of code the DATA holds the address, the number of bytes and the bytes; a 0
ends it.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from epyxbin import load_bin      # noqa: E402

WIDTH = 78


def data_lines(blocks, number):
    values = []
    for addr, code in blocks:
        values += [addr, len(code), *code]
    values.append(0)
    lines, line = [], ""
    for v in map(str, values):
        if line and len(line) + 1 + len(v) > WIDTH:
            lines.append(line)
            line = ""
        line += "," + v if line else "%d DATA %s" % (number + len(lines), v)
    return lines + [line]


def merge(blocks):
    """HandyAsm splits long code into several blocks: join adjacent ones."""
    out = []
    for addr, code in blocks:
        if out and out[-1][0] + len(out[-1][1]) == addr:
            out[-1] = (out[-1][0], out[-1][1] + code)
        else:
            out.append((addr, code))
    return out


def replace(listing, blocks):
    lines = listing.splitlines()
    for i, line in enumerate(lines):
        m = re.match(r"(\d+) REM MACHINE CODE", line)
        if m:
            break
    else:
        raise SystemExit('no "REM MACHINE CODE" line')
    j = i + 1
    while j < len(lines) and re.match(r"\d+ DATA ", lines[j]):
        j += 1
    new = data_lines(blocks, int(m.group(1)) + 1)
    after = re.match(r"\d+", lines[j]) if j < len(lines) else None
    if after and int(after.group()) <= int(m.group(1)) + len(new):
        raise SystemExit("the DATA lines run into line " + after.group())
    return "\n".join(lines[:i + 1] + new + lines[j:]) + "\n"


def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    blocks = merge(load_bin(sys.argv[2])[2])
    text = replace(open(sys.argv[1]).read(), blocks)
    with open(sys.argv[1], "w") as f:
        f.write(text)
    print("%s: %d bytes of machine code" % (sys.argv[1], sum(len(c) for _, c in blocks)))


if __name__ == "__main__":
    main()
