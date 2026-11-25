#!/usr/bin/env python3
"""Lynx cartridge boot-block security, reimplemented from the Epyx
Handy Cartridge Encryption System (https://github.com/AtariLynx/handy-encryption).

Pieces (all pure Python, no Amiga tooling required):
  buildchk  - hash the ROM image and derive the boot block check string
              (buildchk.c) and the first two directory entries (romdir.i)
  premod    - difference-encode 50-byte plaintext blocks (premod.c)
  rsa       - RSA sign/encrypt with the Epyx private key (realbig)
  postmod   - reverse each 51-byte block and prefix the block count (postmod.c)
  buildrom  - write the two encrypted frames over the start of the ROM (buildrom.c)
"""
import sys

BLOCK = 51                 # RSA block size in bytes
PLAIN = BLOCK - 1          # plaintext bytes per block
HASH_COUNT = 2
BUFFERLENGTH = 32
RESULTLENGTH = BUFFERLENGTH // 2
ROMDIR_ENTRY_SIZE = 8
ROMDIR_OFFSET, ROMDIR_DEST, ROMDIR_SIZE = 1, 4, 6

# Public modulus (as used by the Mikey boot ROM); exponent e = 3.
PUBLIC_MOD = bytes([
    0x35, 0xB5, 0xA3, 0x94, 0x28, 0x06, 0xD8, 0xA2, 0x26, 0x95,
    0xD7, 0x71, 0xB2, 0x3C, 0xFD, 0x56, 0x1C, 0x4A, 0x19, 0xB6,
    0xA3, 0xB0, 0x26, 0x00, 0x36, 0x5A, 0x30, 0x6E, 0x3C, 0x4D,
    0x63, 0x38, 0x1B, 0xD4, 0x1C, 0x13, 0x64, 0x89, 0x36, 0x4C,
    0xF2, 0xBA, 0x2A, 0x58, 0xF4, 0xFE, 0xE1, 0xFD, 0xAC, 0x7E,
    0x79])
# Private exponent, reconstructed from the three Epyx key diskettes
# (handy-encryption/keyfiles/private.key).
PRIVATE_EXP = bytes.fromhex(
    "23ce6d0d7004906c19b93a4bcc28a8e412dc11246d2019557987ab5ca818a3d3"
    "c8e3276d4270cb8021d6bda4296d47b1e5e2a3")

N = int.from_bytes(PUBLIC_MOD, "big")
D = int.from_bytes(PRIVATE_EXP, "big")

# sbox after NUMSHUFFLES passes of the boot block's poly-counter RNG (buildchk.c)
SBOX = bytes([
    0x42,0x47,0x8A,0x1B,0x01,0x53,0x68,0x1F,0x30,0x7A,0x14,0x84,0x05,0xFA,0xC6,0xAD,
    0xD8,0xFB,0xD2,0x0D,0x64,0x9D,0x93,0xF4,0x49,0x21,0x76,0xD5,0x6F,0xBB,0x9E,0xDC,
    0x92,0x8C,0x31,0x60,0x26,0xA8,0xC7,0x3E,0xB8,0x7E,0xCE,0xC1,0xDD,0x9B,0xF9,0xC2,
    0x97,0xF5,0xFC,0xBE,0xA9,0x3B,0x9C,0x6D,0xAA,0x10,0xE4,0x43,0xD1,0x5E,0x0E,0xB1,
    0xCB,0xC5,0xB3,0x94,0x44,0x4E,0xC8,0xF8,0xEC,0x5F,0xCA,0xE6,0x0F,0x8B,0x1C,0x4A,
    0x0C,0x06,0xE3,0x2F,0xE5,0x19,0x1A,0x2E,0x69,0x88,0xEF,0x0B,0x9A,0x46,0x55,0x3A,
    0x11,0x1D,0xA5,0xC0,0x87,0x48,0x29,0x17,0x8D,0x78,0xAB,0xEE,0x7D,0x54,0x08,0x1E,
    0xA0,0xED,0x6C,0x13,0xD9,0xB9,0x81,0xAE,0x95,0xA3,0x18,0xD7,0x66,0xBA,0x99,0xEA,
    0xD3,0xA7,0xF2,0xD6,0x04,0xA1,0xF3,0x5B,0x77,0x3D,0xA6,0x09,0xB4,0x86,0x6B,0x4F,
    0xDE,0x50,0x52,0x22,0x2B,0x16,0x57,0xDF,0x65,0x4D,0xE0,0xAF,0xCD,0x3C,0x90,0x72,
    0x5A,0xF0,0xE2,0x2A,0x8F,0xE9,0xFF,0x28,0xB6,0x89,0xB2,0xF1,0x9F,0x61,0x6A,0x12,
    0x80,0x98,0x37,0x67,0xFE,0xB7,0x41,0x45,0x2D,0x6E,0xCF,0x75,0x0A,0x25,0xE1,0x7F,
    0xAC,0x2C,0x82,0x7B,0x23,0x4C,0x4B,0x33,0x58,0x32,0xF7,0x35,0xEB,0x85,0xC4,0xBF,
    0x8E,0x5D,0x63,0x5C,0x39,0x3F,0xA4,0xE8,0xBD,0x36,0x00,0x71,0xF6,0x51,0x20,0xCC,
    0x27,0xB0,0xD0,0xDA,0x96,0x74,0xBC,0x24,0xB5,0xE7,0x02,0x91,0xC9,0x07,0x59,0x79,
    0xC3,0xA2,0x83,0x15,0x40,0x56,0x34,0x03,0xDB,0xD4,0x62,0xFD,0x73,0x70,0x7C,0x38])


def premod(plain: bytes) -> bytes:
    """Difference-encode plaintext into 51-byte RSA input blocks (premod.c)."""
    if len(plain) % PLAIN:
        raise ValueError("plaintext must be a multiple of %d bytes" % PLAIN)
    out = bytearray()
    checksum = 0
    for b in range(len(plain) // PLAIN):
        arr = bytearray(PLAIN)
        for i in range(PLAIN - 1, -1, -1):
            j = plain[b * PLAIN + (PLAIN - 1 - i)]
            arr[i] = (j - checksum) & 0xFF
            checksum = j
        out.append(0x15)
        out += arr
    if checksum:
        raise ValueError("last plaintext byte must be zero (boot ROM checksum)")
    return bytes(out)


def rsa_private(blocks: bytes) -> bytes:
    """Apply the private exponent to each 51-byte big-endian block (realbig)."""
    out = bytearray()
    for b in range(len(blocks) // BLOCK):
        m = int.from_bytes(blocks[b * BLOCK:(b + 1) * BLOCK], "big")
        out += pow(m, D, N).to_bytes(BLOCK, "big")
    return bytes(out)


def postmod(blocks: bytes) -> bytes:
    """Reverse each block and prefix the block count (postmod.c)."""
    nblocks = len(blocks) // BLOCK
    if not 1 <= nblocks <= 5:
        raise ValueError("1..5 blocks per frame")
    out = bytearray([256 - nblocks])
    for b in range(nblocks):
        out += blocks[b * BLOCK:(b + 1) * BLOCK][::-1]
    return bytes(out)


def encrypt_frame(plain: bytes) -> bytes:
    return postmod(rsa_private(premod(plain)))


def decrypt_frame(frame: bytes) -> bytes:
    """Mirror of the Mikey boot ROM decryption; used for self-checks."""
    nblocks = 256 - frame[0]
    out = bytearray()
    acc = 0
    for b in range(nblocks):
        c = int.from_bytes(frame[1 + b * BLOCK:1 + (b + 1) * BLOCK][::-1], "big")
        a = pow(c, 3, N).to_bytes(BLOCK, "big")
        for i in range(BLOCK - 1, 0, -1):
            acc = (acc + a[i]) & 0xFF
            out.append(acc)
    return bytes(out)


def find_directory(image: bytes):
    """Locate the directory the same way buildchk.c does (410, 512 or one page)."""
    pagesize = len(image) // 256
    for j in (410, 512, pagesize):
        k = j + ROMDIR_ENTRY_SIZE
        d0 = image[j + ROMDIR_DEST] | image[j + ROMDIR_DEST + 1] << 8
        d1 = image[k + ROMDIR_DEST] | image[k + ROMDIR_DEST + 1] << 8
        s0 = image[j + ROMDIR_SIZE] | image[j + ROMDIR_SIZE + 1] << 8
        s1 = image[k + ROMDIR_SIZE] | image[k + ROMDIR_SIZE + 1] << 8
        if (image[j + ROMDIR_DEST + 1] >= 0x24 and image[k + ROMDIR_DEST + 1] >= 0x04
                and image[j + ROMDIR_OFFSET + 1] < (pagesize >> 8)
                and image[k + ROMDIR_OFFSET + 1] < (pagesize >> 8)
                and d0 + s0 <= 0xFC00 and d1 + s1 <= 0xFC00):
            return j
    raise ValueError("Invalid directory structure in ROM file")


def romdir_equates(image: bytes) -> str:
    j = find_directory(image)
    lines = []
    for n in range(2):
        e = image[j + n * ROMDIR_ENTRY_SIZE:j + (n + 1) * ROMDIR_ENTRY_SIZE]
        lines.append("FILE%dPAGE\t.EQ $%02x" % (n, e[0]))
        lines.append("FILE%dOFFSET\t.EQ $%02x%02x" % (n, e[2], e[1]))
        lines.append("FILE%dADDRESS\t.EQ $%02x%02x" % (n, e[5], e[4]))
        lines.append("FILE%dSIZE\t.EQ $%02x%02x\n" % (n, e[7], e[6]))
    return "\n".join(lines) + "\n"


def checkstring(image: bytes) -> bytes:
    """One-way hash of the ROM image as performed by the boot block (buildchk.c)."""
    romsize = len(image)
    h0 = bytearray(RESULTLENGTH)
    h1 = bytearray(BUFFERLENGTH)
    j = ((BLOCK * (3 + 5) - 1) + romsize // 4096) & ~(romsize // 4096 - 1)
    while j < romsize:
        s = 0x100
        for i in range(RESULTLENGTH - 1, -1, -1):
            s = image[j] + (s & 0xFF00); j += 1
            for _ in range(romsize // 65536 - 1):
                s = (s & 0xFF) + image[j] + (s >> 8); j += 1
            h1[i + RESULTLENGTH] = s & 0xFF
        tick = 0
        s = 0
        for _ in range(HASH_COUNT):
            for i in range(BUFFERLENGTH - 1, -1, -1):
                s = (s & 0xFF) + h1[i] + (s >> 8)
                h1[i] = s & 0xFF
                s = (s & 0xFF) + tick + (s >> 8)
                s = SBOX[s & 0xFF] + (s & 0xFF00)
                tick = (tick + 1) & 0xFF
        for i in range(RESULTLENGTH):
            h1[i] ^= h0[i]
            h0[i] = h1[i]
    return bytes(h0)


def buildrom(image: bytes, frame1: bytes, frame2: bytes) -> bytes:
    out = bytearray(image)
    out[0:len(frame1)] = frame1
    out[len(frame1):len(frame1) + len(frame2)] = frame2
    return bytes(out)


if __name__ == "__main__":
    # self test against the handy-encryption example when run with its path
    import os
    ex = sys.argv[1] if len(sys.argv) > 1 else "."
    rd = lambda n: open(os.path.join(ex, n), "rb").read()
    plain1, plain2 = rd("boot.raw"), rd("boot2.raw")
    assert premod(plain1) == rd("input1"), "premod mismatch"
    assert rsa_private(rd("input1")) == rd("output1"), "rsa mismatch"
    assert postmod(rd("output1")) == rd("boot_enc.raw"), "postmod mismatch"
    assert encrypt_frame(plain2) == rd("boot2_enc.raw"), "frame2 mismatch"
    assert decrypt_frame(rd("boot_enc.raw")) == plain1, "decrypt mismatch"
    unenc = rd("mandel_unecnrypted.rom")
    cs = checkstring(unenc)
    assert cs == plain1[133:149], "checkstring mismatch %s" % cs.hex()
    assert buildrom(unenc, rd("boot_enc.raw"), rd("boot2_enc.raw")) == rd("mandel.rom")
    print("lynxcrypt self-test OK")
