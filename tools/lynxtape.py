#!/usr/bin/env python3
"""
lynxtape.py - the "cassette recorder" for BASIC's LOAD and SAVE over ComLynx.

    lynxtape.py [-p PORT] save FILE    type SAVE, record the program to FILE
    lynxtape.py [-p PORT] load FILE    type LOAD, play FILE back to the Lynx

BASIC must be at its OK prompt.  Close the terminal program first: the
serial port can be opened by one program at a time.  Serial settings are
the terminal's: 9600 baud, 8 data bits, mark parity, 1 stop bit (8M1).

FILE is the tape exactly as it travels on the wire, two Apple II style
records (see docs/lynx-driver.md, "LOAD and SAVE"):

    SYN  size-lo size-hi x       checksum      header: x is unused
    SYN  size+1 program bytes    checksum      TXTTAB..VARTAB inclusive

SYN is $16, the checksum is $FF XOR every byte of the record.  A tape only
loads into a Lynx BASIC with the same token table (same build of m6502.src).

Requires pyserial (pip install pyserial).
"""
import argparse
import os
import sys
import time

SYN = 0x16


def checksum(data):
    s = 0xFF
    for b in data:
        s ^= b
    return s


def find_tape(data):
    """Return (start, end) of a complete tape in data, None if incomplete.
    Bytes before the first SYN (echoed command, CR LF) are skipped.
    Raises ValueError on a checksum error."""
    i = data.find(bytes([SYN]))
    if i < 0 or len(data) < i + 6:
        return None
    header, chk = data[i + 1:i + 4], data[i + 4]
    if checksum(header) != chk:
        raise ValueError("header checksum error")
    j = i + 5
    if data[j] != SYN:
        raise ValueError("no SYN before the program record")
    n = (header[0] | header[1] << 8) + 1
    if len(data) < j + 2 + n:
        return None
    if checksum(data[j + 1:j + 1 + n]) != data[j + 1 + n]:
        raise ValueError("program checksum error")
    return i, j + 2 + n


def tape_info(tape):
    size = tape[1] | tape[2] << 8
    return "%d bytes of program, %d byte tape" % (size, len(tape))


def read_until(ser, done, timeout):
    """Read until done(data) is true or nothing arrived for timeout seconds."""
    data = bytearray()
    last = time.time()
    while not done(data):
        chunk = ser.read(ser.in_waiting or 1)
        if chunk:
            data += chunk
            last = time.time()
        elif time.time() - last > timeout:
            break
    return bytes(data)


def save(ser, path):
    ser.reset_input_buffer()
    ser.write(b"SAVE\r")

    def done(data):
        try:
            return find_tape(data) is not None
        except ValueError:
            return True
    data = read_until(ser, done, 3.0)
    span = find_tape(data)              # raises on a checksum error
    if span is None:
        raise SystemExit("no complete tape received (is BASIC at the OK prompt?)")
    tape = data[span[0]:span[1]]
    with open(path, "wb") as f:
        f.write(tape)
    print("saved %s: %s" % (path, tape_info(tape)))


def read_tape(path):
    tape = open(path, "rb").read()
    try:
        ok = find_tape(tape) == (0, len(tape))
    except ValueError as e:
        raise SystemExit("%s: %s" % (path, e))
    if not ok:
        raise SystemExit("%s is not a complete tape" % path)
    return tape


def load(ser, path, tape):
    ser.reset_input_buffer()
    ser.write(b"LOAD\r")
    # ComLynx is half duplex: wait for BASIC's CR LF after the command line
    # (our own echo has no LF) before sending, so the two do not collide.
    if b"\n" not in read_until(ser, lambda d: b"\n" in d, 3.0):
        raise SystemExit("no response to LOAD (is BASIC at the OK prompt?)")
    ser.write(tape)
    ser.flush()
    reply = read_until(ser, lambda d: False, 1.0)   # our echo, then BASIC
    if reply.rstrip(b"\r\n").endswith(b"LOADED"):   # older cartridges: no CR LF
        print("loaded %s: %s" % (path, tape_info(tape)))
    elif b"ERR" in reply[-16:]:
        raise SystemExit("the Lynx reported a checksum error; the program was cleared")
    else:
        raise SystemExit("unexpected reply: %r" % reply[-40:])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-p", "--port", default=os.environ.get("LYNX_PORT", "/dev/ttyUSB0"),
                    help="serial port (default $LYNX_PORT or /dev/ttyUSB0)")
    ap.add_argument("command", choices=("save", "load"))
    ap.add_argument("file")
    args = ap.parse_args()
    tape = read_tape(args.file) if args.command == "load" else None
    try:
        import serial
    except ImportError:
        raise SystemExit("pyserial is required: pip install pyserial")
    try:
        ser = serial.Serial(args.port, 9600, bytesize=serial.EIGHTBITS, parity=serial.PARITY_MARK,
                            stopbits=serial.STOPBITS_ONE, timeout=0.1)
    except serial.SerialException as e:
        raise SystemExit("%s: %s" % (args.port, e))
    with ser:
        try:
            if tape is None:
                save(ser, args.file)
            else:
                load(ser, args.file, tape)
        except ValueError as e:
            raise SystemExit("tape error: %s" % e)


if __name__ == "__main__":
    main()
