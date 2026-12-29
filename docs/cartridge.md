# Cartridge image, boot block and output formats

## ROM layout (`src/basic.hsf`, `src/cartdefs.i`)

HandyROM builds a 128 KB image (256 pages × 512 bytes) with a file
directory after the 410 byte boot block:

| Offset | Content |
| --- | --- |
| `$0000`–`$0199` | Boot block: 154 + 256 bytes, two RSA encrypted frames (zeros in `basic.rom`) |
| `$019A`–`$01A9` | Directory: 2 entries × 8 bytes (`page, offset(2), flag, dest(2), size(2)`) |
| `$01AA`– | File 0: boot screen, 1755 bytes, loaded to `$2400` |
| page `$04`– | File 1: driver + BASIC, about 11.4 KB, loaded to `$0400`, which is also the entry point |

The directory layout is the one from the SDK's `cartdefs.i`; `ROM_HEADER_SIZE`
is 410 like the encryption kit's `cartdefs.i`. HandyROM reads
`cartdefs.i` itself, so it must contain plain `.EQU`s only (it does not
know `#IFNDEF`).

File 0 is what the boot ROM shows while the boot block verifies the
cartridge: 32 palette bytes and a sprite chain. File
0 is overwritten after the picture is drawn (the boot block's S-box lives
at `$2400`), so its size only matters for ROM space and loading time. The boot
block requires file 0 at or above `$2400` and file 1 at or above `$0400` (the
boot screen is rendered at `$0400`–`$23FF` while the loader runs).

## The boot screen

The picture is a 65C02 chip on a circuit board with the title below it.
`src/title.src` builds it from two files written by [HandyCraft](handycraft.md):
the palette `src/sprites/bootpal.src` (`P`) and `src/sprites/boottitle.src` (`G`) with
three linked sprites:

| Sprite | Content | Position |
| --- | --- | --- |
| `bootback` | the board, 2 bits per pixel | 0, 0 |
| `bootchip` | the chip, 3 bits per pixel | 40, 18 |
| `boottext` | the two title lines, 2 bits per pixel | 22, 84 |

The SCBs link to each other in this order, which is also the drawing order: set
`Next Sprite` in HandyCraft (`bootchip`, `boottext`, empty). To change the
screen, write the files again and run `build.sh`.

`boottitle.src` cannot be file 0 by itself. It has no palette and no origin, and
the boot block starts Suzy at the byte after the palette, where HandyCraft's
output has image data. `title.src` therefore puts a hand-written sprite there,
`ClearSprite`, which clears the screen and links to `bootback`. It is one byte of
literal image data stretched to 160×102 (`HSIZE` `$A000`, `VSIZE` `$6600`), 19
bytes in all. Blue Lightning, California Games and Batman Returns start their boot
screens the same way.

The sprites do not cover the whole screen: they are trimmed, and their pen 0 is
transparent. The rest shows the colour of `ClearSprite`: `CLEAR_PEN` in
`title.src`, pen 10, which is black in `bootpal.src`. Pen 0 is the dark green
board colour of the artwork. Pens 10–15 are not used by the picture; if a new
palette gives pen 10 a colour, change `CLEAR_PEN`. The picture does not depend on
what was in the display memory before.

A line of sprite data must not end on the last bit of its last byte, or Suzy
loses the pixel. The present HandyCraft files were checked for this.

### Artwork for Deluxe Paint

`art/boot` has the picture as IFF ILBM files (16 colours, low resolution,
colour number = Lynx pen), the input for HandyCraft:

| File | Content | Size |
| --- | --- | --- |
| `bootscreen.iff` | the whole picture | 160×102 |
| `bootback.iff` | the board only | 160×102 |
| `bootchip.iff` | the chip, colour 0 transparent | 80×42 |
| `boottext.iff` | the two title lines, colour 0 transparent | 115×13 |

In Deluxe Paint III choose a 320×200, 16 colour screen. Load the first two
with *Picture → Load*, the chip and the text with *Brush → Load*, then
*Use Brush Palette*. (The files were checked with netpbm and HandyCraft, not
yet in Deluxe Paint itself.) [HandyCraft](handycraft.md) turns an edited brush
into sprite source.

The files were drawn by `tools/lynx/mktitle.py`, which the build no longer
runs. `python3 tools/lynx/mktitle.py build --iff art/boot` writes them again and
overwrites any changes.

## The Epyx boot block (`src/boot/boot.src`)

The Mikey boot ROM reads the first bytes of the cartridge, RSA-decrypts them
with the public key into `$0200`, and jumps there. Epyx's boot block then:

1. loads file 0 and displays it with Suzy,
2. builds a 256 byte S-box, hashes the cartridge contents (every 16th byte
   block, all 256 pages) and compares the result with the 16 byte check
   string embedded in the block — looping forever on mismatch,
3. clears the palette, loads file 1 and jumps to its load address.

`boot.src` is the original source from `AtariLynx/handy-encryption`
(release 10-Apr-90), unmodified. It needs three generated includes:
`romsize.i` (unused now, `ROMSIZE` comes from `cartdefs.i`), `romdir.i`
(page/offset/dest/size of files 0 and 1) and `checkstring.src` (the hash).
It assembles into two frames: `boot.bin` (`$0200`, 150 bytes, 3 RSA blocks)
and `boot2.bin` (`$0300`, 250 bytes, 5 blocks). Free space is 1 and 6 bytes
respectively — don't touch it.

Because the hash covers the whole ROM, the boot block is rebuilt and
re-encrypted on every build. The check takes a few seconds on the Lynx
(the title screen is visible meanwhile) — this is the normal cartridge boot
delay.

## Encryption (`tools/lynx/lynxcrypt.py`, `mklynx.py encrypt`)

The Amiga kit did this with `buildchk`, `premod`, the RSA program on three
key diskettes, `postmod` and `buildrom`. All are reimplemented in Python:

| Step | Algorithm |
| --- | --- |
| `checkstring` | S-box driven running sum hash of the ROM (buildchk.c), 16 bytes |
| `premod` | each 50 byte plaintext block is difference coded backwards and prefixed with `0x15`; the last plaintext byte must be 0 (the boot ROM's accumulator check) |
| RSA | `c = m^d mod N`, 51 byte big-endian numbers; `N` is the public modulus used by the Mikey ROM, `e = 3`, `d` is the Epyx private exponent published in handy-encryption |
| `postmod` | each 51 byte cipher block is byte-reversed; a frame is `256-blocks` followed by the blocks |
| `buildrom` | frames are written over the start of the ROM |

`python3 tools/lynx/lynxcrypt.py path/to/handy-encryption/example/complete`
checks every step against the original tool outputs (`input1`, `output1`,
`boot_enc.raw`, `mandel.rom`) and passes. `mklynx.py encrypt` additionally
decrypts its own output the way the boot ROM does and asserts the round trip.

## Output files

| File | Format | Use |
| --- | --- | --- |
| `build/basic.lnx` | 64 byte `LYNX` header (page size 512, version 1, name "Microsoft BASIC") + encrypted ROM | Gearlynx, Handy, Mednafen, flash cartridges. Boots through the real boot ROM. |
| `build/basic_enc.rom` | encrypted ROM without header (`.lyx`) | EPROM burning, `RomSplit` |
| `build/basic.rom` | unencrypted HandyROM image | Howard board / Handebug `CARTLOAD`, HandyROM style development |
| `build/basic.bin` | HandyAsm `.bin`, blocks at `$0400` and `$1000` | input for HandyROM |
| `build/basic.sym` | text symbols | auto-loaded by Gearlynx next to `basic.lnx` |

The `.lnx` header is the one introduced by the Handy emulator: `"LYNX"`,
`u16 page_size_bank0`, `u16 page_size_bank1`, `u16 version=1`,
`char[32] name`, `char[16] manufacturer`, `u8 rotation`, then the
fields later emulators and flash cartridges added: `u8 audin`, `u8 eeprom`,
2 spare bytes, `u8 sd_api`. `mklynx.py` writes rotation 0, AUDIN 0, EEPROM
`$40` and SD API 0: bit 6 of the EEPROM byte ("SD") with SD API 0 selects
the GameDrive's file commands, used by LOAD/SAVE for `/BASIC.TAP` (see
[decisions.md](decisions.md#d24--the-gamedrives-memory-card-is-a-second-tape-file-basictap-user));
bits 0–2 = 0 mean no EEPROM chip. Gearlynx reads these fields; emulators
that do not know them ignore them. They are outside the ROM image, so the
boot block's hash does not cover them.
