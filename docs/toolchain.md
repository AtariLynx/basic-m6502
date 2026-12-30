# Toolchain

## Original Epyx tools under vamos

The dev container feature `.devcontainer/features/epyx-sdk` holds the Handy
development system (release 1.6, 1991): the Amiga executables in `HANDY` and
the 6502 sources in `6502`. It installs both in `/opt/epyx`. The tools are
68000 AmigaOS "hunk" binaries. They are run with **vamos**, the AmigaOS CLI
emulator from
[amitools](https://github.com/cnvogelg/amitools), which loads hunk files and
emulates `exec.library`/`dos.library` calls on top of a 68000 CPU core
(`machine68k`). No Kickstart ROM is needed.

| Tool | Purpose here |
| --- | --- |
| `asm` | HandyAsm 1.12 (doc: `HandyAsm_1.3.3.doc`), 65C02 cross assembler |
| `handyrom` | HandyROM A0.07: builds the cartridge image from a `.hsf` specification |
| `asmstrip`, `download`, `Handebug`, … | Not used by the build; kept as the complete kit |

### Running a tool

`asm`, `asmstrip` and `handyrom` are normal commands, which work in the
current directory:

```bash
cd src && asm basic.src +O/build/basic.bin      # a leading / is the parent directory
```

They run vamos with `/opt/epyx/vamosrc`, which defines the assigns of an Epyx
Amiga: `HANDY:` (the tools) and `6502:` (`include`, `macros`, `src`, `fonts`
and `examples`). The sources use one file of it, `6502:include/harddefs.i`.

`basic.hsf` and `sim.src` also need `src:`, which the commands do not define.
Start vamos with the same configuration and that volume for them, as
`build.sh` does:

```bash
cd build && vamos -q -c /opt/epyx/vamosrc -V "src:$PWD/../src" -- handyrom src:basic.hsf
```

HandyROM reads and writes the files named in `basic.hsf` in the current
directory. HandyAsm options are `+O` output, `+L` listing, `+S` symbols, `+D`
define, `+I` include path.

### Building an unencrypted ROM on AmigaOS

`src/Makefile` is for the Epyx `make`. It needs only the `src` directory and
the installed SDK, whose `6502:` and `handy:` assigns it
uses. Assign `src:` too; replace `Work:basic` with the actual location:

```text
Assign src: Work:basic/src
CD src:
handy:make
```

Without an installed SDK, copy `.devcontainer/features/epyx-sdk` to the Amiga
and assign `handy:` to its `HANDY` and `6502:` to its `6502`.

`src` must be the current directory; everything is written there. The
generated sources `m6502.src` and `font4x6.src` are committed, but `make` does not generate them: run `build.sh` after a change of
`m6502.asm` or the font. `handy:make -n` shows the commands without running
them. The default configuration enables SERIAL, LCD and KEYBOARD.

| Output in `src` | |
| --- | --- |
| `basic.bin`, `title.bin` | assembler output; all that the `assemble` target makes |
| `basic.sym` | symbols for Handebug, in HandyAsm's format |
| `basic.lst` | listing |
| `basic.rom` | the cartridge, unencrypted |
| `basic.dir` | listing of the ROM directory |

`basic.bin`, `title.bin`, `basic.sym` and `basic.rom` are the same bytes every
time the same sources are built; `basic.bin`, `title.bin` and `basic.rom` are
also the same as those of `build.sh`. `basic.lst` has the date and time on
every page.

To check the makefile without an Amiga, `make -n` works under vamos (put `--`
in front, or vamos takes the option for its own) and prints the commands to
run. `make` itself crashes there when it starts a command with arguments: it
takes the BCPL registers of its CLI process from the stack, and vamos does not
put them there.

As in the SDK examples, HandyROM reads the assembler output directly; no conversion is
needed ([why](translation.md#page-zero-is-only-reserved)). This ROM is
unencrypted; this makefile does not generate an encrypted ROM or `.lnx`.

### The HandyAsm division-by-zero under vamos

After a successful assembly HandyAsm prints statistics including "lines per
hour". Elapsed time comes from a VBLANK interrupt server it installs with
`AddIntServer()`; vamos accepts the call but never runs the server, so the
tick count stays zero. When more than 500 lines assembled with no errors the
assembler divides `lines*3600` by zero (68000 exception 5) *after* writing
the `.bin`/`.lst`/`.sym` files but before printing the summary and setting
the exit code. The fault was located with vamos' instruction trace
(`vamos -I -r -L trace.log`) and the hunk disassembled with capstone:

```
003408  move.l #$e10,d1 ; 3600
00340e  move.l $28.l,d0 ; line count
003414  jsr    $8e70.l  ; lmul
00341a  move.l $18.l,d1 ; elapsed ticks (always 0 under vamos)
003420  jsr    $8760.l  ; ldiv  -> division by zero
```

The guard before it is `cmpi.l #500,lines / ble.b skip`; the `install.sh` of
`epyx-sdk` turns the `ble.b` (6F 2C) into `bra.b` (60 2C) at file offset
`0xA9E`, so the statistic is never printed. Nothing else changes. The patched
copy is `/opt/epyx/patched/asm`, which `HANDY:` finds first; the original `asm`
stays pristine.

### Installing vamos, the SDK and the encryption

```bash
pip install amitools==0.11.0 machine68k==0.5.3 greenlet==3.5.6
```

Use `--break-system-packages` on Debian/Ubuntu Python if needed. These are the
versions pinned in the dev container, which also pins py65 and pyserial.
The base image and OS packages are not pinned, so this is not a fully locked
build environment.

Or use the dev container feature `.devcontainer/features/vamos`. Outside the
dev container, install the SDK and the encryption with their own scripts:

```bash
sudo sh .devcontainer/features/epyx-sdk/install.sh
sudo sh .devcontainer/features/epyx-encryption/install.sh
```

## Python tools (`tools`)

| Script | Role |
| --- | --- |
| `m10toasm.py` | MACRO-10 → HandyAsm translator ([translation.md](translation.md)) |
| `mkfont.py` | Generates `src/font4x6.src` from ASCII art glyph definitions |
| `mktitle.py` | Drew the original boot screen and its IFF files in `art/boot`; not used by the build ([cartridge.md](cartridge.md#artwork-for-deluxe-paint)). `test_mktitle.py` checks its sprite packer |
| `epyxbin.py` | Reader/writer for HandyAsm's `.bin` object format |
| `mklynx.py` | Puts the 64 byte `.lnx` header in front of a ROM image |
| `sym2txt.py` | HandyAsm binary symbol file → `NAME EQU $ADDR` text for Gearlynx |
| `glmcp.py` | Gearlynx MCP (HTTP) client used for headless testing |
| `simbasic.py` + `sim/sim.src` | py65 harness running the translated BASIC with host stdio ([testing.md](testing.md)) |
| `mkadf.sh` | Makes `build/basic.adf`, an Amiga floppy image with the `art` and `src` folders (needs `xdftool` from amitools) |

## HandyAsm `.bin` object format

Reverse engineered from the assembler output (used by `epyxbin.py` and
HandyROM):

```
01 lo hi          set origin
12 lo hi <data>   data block of lo|hi<<8 bytes at the current origin
03 lo hi          run address (.RU)
00                end
```

Each `.DS`/`.OR` writes a new origin record, so a source with scattered
`.DS` reservations produces many small blocks. HandyROM takes the lowest
and highest address of a `.bin` as the file's RAM destination and size. The
blocks may be in any order; gaps between them are filled with zeros.

## HandyAsm symbol file

Records of a zero terminated name followed by a little-endian 16 bit value,
terminated by an empty name. The Epyx tools use the extension `.sym`, and so
does the text file that Gearlynx loads automatically when it is named like the
ROM. They are kept in different directories:

| File | Format | For |
| --- | --- | --- |
| `src/basic.sym` (Amiga build), `build/handy/basic.sym` (`build.sh`) | HandyAsm | Handebug |
| `build/basic.sym`, next to `basic.lnx` | text, made by `sym2txt.py` | Gearlynx |

## Build steps (`build.sh`)

1. `m10toasm.py` generates `src/m6502.src`
2. `mkfont.py src/font4x6.src`
3. HandyAsm `basic.src` → `build/basic.bin`, `.lst`, `build/handy/basic.sym` (+ `sym2txt.py` → `build/basic.sym`)
4. HandyAsm `title.src` (with `boot/boottitle.src` and `boot/bootpal.src`) → `build/title.bin`
5. HandyROM `src/basic.hsf` → `build/basic.rom`
6. `epyx-encrypt` → `build/basic.lyx` ([cartridge.md](cartridge.md#encryption-epyx-encrypt))
7. `mklynx.py` → `build/basic.lnx`
