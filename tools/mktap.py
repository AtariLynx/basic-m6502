#!/usr/bin/env python3
"""
mktap.py - turn a BASIC listing into a tape for LOAD.

    mktap.py [-c] GAME.bas [GAME.tap]

Tokenises the listing as BASIC's CRUNCH does and writes the two records that
SAVE would have sent (see lynxtape.py for the format).  Load the result with
lynxtape.py (Lynx) or glmcp.py (Gearlynx).

The token table is read from src/m6502.src, so the tape matches the cartridge
built from the same source.  Blank lines in the listing are skipped.

-c makes a compact tape: without the REM lines and the spaces that BASIC does
not need.  It takes less memory and loads faster, but LIST is harder to read.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lynxtape import SYN, checksum, tape_info      # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, "src", "m6502.src")

TXTTAB = 0x3101             # program start; LOAD relinks, so any value works
BUFLEN = 160                # longest line that can be typed or edited
MAXLINE = 63999


def read_tokens(path=SOURCE):
    """The reserved words in token order ($80 = first), from RESLST."""
    words, word = [], ""
    lines = iter(open(path, encoding="latin-1"))
    for line in lines:
        if line.startswith("RESLST"):
            break
    else:
        raise SystemExit("%s: RESLST not found" % path)
    while True:
        m = re.match(r'\w*\s+\.(AT|BY)\s+("[^"]*"|\'.\'|[\d+]+)', line)
        if m and m.group(1) == "AT":
            words.append(m.group(2)[1:-1])
        elif m:
            arg = m.group(2)
            code = ord(arg[1]) if arg[0] == "'" else sum(map(int, arg.split("+")))
            if code == 0:
                return words
            word += chr(code & 0x7F)
            if code & 0x80:                 # bit 7 marks the last character
                words.append(word)
                word = ""
        line = next(lines)


def crunch(text, words, compact=False):
    """Tokenise one line, without its number, as CRUNCH does."""
    out, i = bytearray(), 0
    data = False                            # in DATA: copied up to the ":"
    data_field_start = False
    while i < len(text):
        c = text[i]
        if c == '"':
            end = text.find('"', i + 1)
            end = len(text) if end < 0 else end + 1
            out += text[i:end].encode("ascii")
            data_field_start = False
            i = end
            continue
        if c == " " and compact and (not data or data_field_start):
            i += 1
            continue
        if c == ":":
            data = False
        elif data and c == ",":
            data_field_start = True
        elif data and c != " ":
            data_field_start = False
        if data or c == " " or "0" <= c <= ";":
            out.append(ord(c))
            i += 1
            continue
        if c == "?":
            out.append(0x80 + words.index("PRINT"))
            i += 1
            continue
        for n, word in enumerate(words):
            if text.startswith(word, i):
                out.append(0x80 + n)
                i += len(word)
                if word == "REM":
                    out += text[i:].encode("ascii")
                    return bytes(out)
                data = word == "DATA"
                data_field_start = data
                break
        else:
            out.append(ord(c))
            i += 1
    return bytes(out)


def jump_targets(body, words):
    """Find literal jump targets outside strings, DATA and REM."""
    jump_tokens = {0x80 + words.index(word) for word in ("GOTO", "GOSUB", "THEN", "RUN")}
    data_token = 0x80 + words.index("DATA")
    rem_token = 0x80 + words.index("REM")
    data = False
    i = 0
    while i < len(body):
        c = body[i]
        if c == ord('"'):
            end = body.find(b'"', i + 1)
            i = len(body) if end < 0 else end + 1
            continue
        if c == ord(":"):
            data = False
        elif not data and c == rem_token:
            break
        elif not data and c == data_token:
            data = True
        elif not data and c in jump_tokens:
            j = i + 1
            while j < len(body):
                while j < len(body) and body[j] == ord(" "):
                    j += 1
                start = j
                while j < len(body) and ord("0") <= body[j] <= ord("9"):
                    j += 1
                if j == start:
                    break
                yield int(body[start:j])
                while j < len(body) and body[j] == ord(" "):
                    j += 1
                if j == len(body) or body[j] != ord(","):
                    break
                j += 1
        i += 1


def program(listing, words, compact=False):
    """The program text TXTTAB..VARTAB-1 for a listing."""
    out, last = bytearray(), -1
    dropped = set()
    targets = set()
    for n, line in enumerate(listing.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        m = re.match(r"(\d+) *(.*)", line)
        if not m or not m.group(2):
            raise SystemExit("line %d: no line number or no statement" % n)
        number = int(m.group(1))
        if not last < number <= MAXLINE:
            raise SystemExit("line %d: line number %d out of order or too large" % (n, number))
        if len(line) >= BUFLEN:
            raise SystemExit("line %d: too long to edit on the Lynx (%d characters)" % (n, len(line)))
        if not line.isascii():
            raise SystemExit("line %d: not ASCII" % n)
        last = number
        if compact and m.group(2).startswith("REM"):
            dropped.add(number)
            continue
        body = crunch(m.group(2), words, compact)
        if compact:
            targets.update(jump_targets(body, words))
        link = TXTTAB + len(out) + 4 + len(body) + 1
        out += link.to_bytes(2, "little") + number.to_bytes(2, "little") + body + b"\0"
    for target in sorted(targets & dropped):
        raise SystemExit("line %s is a REM line and a jump target: not possible with -c" % target)
    return bytes(out) + b"\0\0"


def record(data):
    return bytes([SYN]) + data + bytes([checksum(data)])


def make_tape(prog):
    # SAVE sends TXTTAB..VARTAB inclusive: one byte more than the size
    return record(len(prog).to_bytes(2, "little") + b"\0") + record(prog + b"\0")


def main():
    args = sys.argv[1:]
    compact = args[:1] == ["-c"]
    args = args[compact:]
    if len(args) not in (1, 2):
        raise SystemExit(__doc__)
    src = args[0]
    dst = args[1] if len(args) > 1 else os.path.splitext(src)[0] + ".tap"
    tape = make_tape(program(open(src, encoding="utf-8").read(), read_tokens(), compact))
    with open(dst, "wb") as f:
        f.write(tape)
    print("wrote %s: %s" % (dst, tape_info(tape)))


if __name__ == "__main__":
    main()
