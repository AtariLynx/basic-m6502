#!/usr/bin/env python3
"""
simbasic.py - run the translated Microsoft BASIC on a py65 6502 simulator.

    simbasic.py sim.bin [--input FILE|-] [--interactive] [--max-cycles N]

Used to validate the MACRO-10 -> HandyAsm translation independently of the
Lynx hardware.  The harness (tools/lynx/sim/sim.src) maps simple I/O ports:
    $F001 write  : character output
    $F004 read   : blocking character input (simulation ends on EOF)
    $F005 read   : peek next character (0 = none)
    $F006 read   : get next character (0 = none)
    $F0FF write  : exit
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from epyxbin import load_bin  # noqa: E402

from py65.devices.mpu65c02 import MPU  # noqa: E402
from py65.memory import ObservableMemory  # noqa: E402


class Sim:
    def __init__(self, image, run, input_bytes, interactive, echo):
        self.mem = ObservableMemory()
        self.mpu = MPU(memory=self.mem)
        for i, b in enumerate(image):
            self.mem[i] = b
        self.mpu.pc = run
        self.input = bytearray(input_bytes)
        self.interactive = interactive
        self.echo = echo
        self.output = bytearray()
        self.done = False
        self.eof = False
        self.mem.subscribe_to_write([0xF001], self.on_out)
        self.mem.subscribe_to_write([0xF0FF], self.on_exit)
        self.mem.subscribe_to_read([0xF004], self.on_in)
        self.mem.subscribe_to_read([0xF005], self.on_peek)
        self.mem.subscribe_to_read([0xF006], self.on_get)

    def on_out(self, addr, value):
        self.output.append(value)
        if self.echo:
            sys.stdout.write(chr(value) if 32 <= value < 127 or value in (10, 13) else "")
            sys.stdout.flush()

    def on_exit(self, addr, value):
        self.done = True

    def refill(self):
        if self.input or not self.interactive:
            return
        try:
            line = sys.stdin.readline()
        except KeyboardInterrupt:
            line = "\x03"
        if not line:
            self.eof = True
            return
        self.input += line.rstrip("\n").encode("latin-1") + b"\r"

    def on_in(self, addr):
        self.refill()
        if not self.input:
            self.eof = True
            self.done = True
            return 13
        return self.input.pop(0)

    def on_peek(self, addr):
        return self.input[0] if self.input else 0

    def on_get(self, addr):
        return self.input.pop(0) if self.input else 0

    def run(self, max_cycles):
        cycles = 0
        while not self.done and cycles < max_cycles:
            self.mpu.step()
            cycles += 1
        return cycles


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("bin")
    ap.add_argument("--input", "-i", help="file with BASIC input lines ('-' = stdin)")
    ap.add_argument("--interactive", action="store_true", help="read further input from the terminal")
    ap.add_argument("--max-cycles", type=int, default=50_000_000)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    image, run, blocks = load_bin(args.bin, min_addr=0x0400)
    data = b""
    if args.input:
        f = sys.stdin if args.input == "-" else open(args.input)
        data = "".join(l.rstrip("\n") + "\r" for l in f).encode("latin-1")
    sim = Sim(image, run, data, args.interactive, echo=not args.quiet)
    n = sim.run(args.max_cycles)
    if args.quiet:
        sys.stdout.write(sim.output.decode("latin-1").replace("\r", ""))
    print("\n[simulation ended after %d instructions, pc=$%04X%s]" %
          (n, sim.mpu.pc, ", input exhausted" if sim.eof else ""), file=sys.stderr)


if __name__ == "__main__":
    main()
