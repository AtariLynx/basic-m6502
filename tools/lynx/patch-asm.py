#!/usr/bin/env python3
"""
patch-asm.py - make Epyx HandyAsm 1.12 usable under vamos.

HandyAsm installs a VBLANK interrupt server (exec.library/AddIntServer) to
count ticks for its timing statistics.  vamos never runs interrupt servers,
so the tick count stays zero and the "lines per hour" statistic printed for
error free assemblies of more than 500 lines divides by zero (68000
exception 5) before the summary is written and the exit code is set.

The patch turns the conditional branch around that statistic into an
unconditional one:   0x3406: BLE.B $3434 (6F 2C)  ->  BRA.B $3434 (60 2C)
(addresses relative to the code hunk loaded at $2990 as in the vamos trace).

    patch-asm.py tools/handy/asm build/asm-vamos
"""
import sys

OFFSET = 0x0A9E        # file offset of the branch opcode in the code hunk
EXPECT = b"\x6f\x2c"   # BLE.B +$2C
PATCH = b"\x60\x2c"    # BRA.B +$2C


def main():
    src, dst = sys.argv[1], sys.argv[2]
    data = bytearray(open(src, "rb").read())
    if data[OFFSET:OFFSET + 2] == PATCH:
        pass
    elif data[OFFSET:OFFSET + 2] == EXPECT:
        data[OFFSET:OFFSET + 2] = PATCH
    else:
        raise SystemExit("unexpected bytes at offset 0x%X: %s" % (OFFSET, data[OFFSET:OFFSET + 2].hex()))
    open(dst, "wb").write(data)
    print("wrote %s" % dst)


if __name__ == "__main__":
    main()
