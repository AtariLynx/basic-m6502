# Toolchain

## Original Epyx tools under vamos

`tools/handy` holds the Amiga executables of the Handy development system
(release 1.6, 1991). They are 68000 AmigaOS "hunk" binaries. They are run
with **vamos**, the AmigaOS CLI emulator from
[amitools](https://github.com/cnvogelg/amitools), which loads hunk files and
emulates `exec.library`/`dos.library` calls on top of a 68000 CPU core
(`machine68k`). No Kickstart ROM is needed.

| Tool | Purpose here |
| --- | --- |
| `asm` | HandyAsm 1.12 (doc: `HandyAsm_1.3.3.doc`), 65C02 cross assembler |
| `handyrom` | HandyROM A0.07: builds the cartridge image from a `.hsf` specification |
| `asmstrip`, `cmpbin`, `download`, `Handebug`, … | Not used by the build; kept as the complete kit |

### Running a tool

```bash
tools/handy/run-handy.sh asm basic.src +Obuild:basic.bin      # HANDY_CWD=src: to assemble in src/
tools/handy/run-handy.sh handyrom src:basic.hsf
```

`run-handy.sh` defines the AmigaDOS volumes `basic:` (the project root),
`handy:` (tools/handy), `6502:` and `src:` (src/) and `build:` (build/), and
sets the Amiga current directory to `basic:build` (override with `HANDY_CWD`).
`basic.hsf` names its files `/build/...`, relative to the parent of the
current directory, so HandyROM must run in a directory inside `basic:`. HandyAsm options are
`+O` output, `+L` listing, `+S` symbols, `+D` define, `+I` include path.

### Building an unencrypted ROM on AmigaOS

`src/Makefile` is for the `make` executable in the project root. With the
project available on an Amiga volume, create the `build` directory next to
`src` and `art` if it does not exist, and assign `src:` and `6502:` to the
`src` directory and `handy:` to `tools/handy`. For example, replace `Work:basic` below with
the actual project location:

```text
Assign src: Work:basic/src
Assign 6502: Work:basic/src
Assign handy: Work:basic/tools/handy
CD Work:basic/src
/make
```

The makefile names build output `/build/...` (on the Amiga a leading `/` is
the parent directory) and sources relative to `src`, so `src` must be the
current directory. It uses only sources in `src`: the generated `m6502.src`,
`m6502-nodisk.src` and `font4x6.src` are committed. `/make -n` shows the
commands without running them. The default configuration enables SERIAL, LCD and KEYBOARD.
The `assemble` target builds only `basic.bin` and `title.bin`.

The default target assembles `basic.bin` and `title.bin` and then invokes
HandyROM with `src:basic.hsf`, producing `build/basic.rom`. HandyROM also
writes a listing of the ROM directory, `basic.dir`, always in the current
directory: `src` here (ignored by git), `build` with `build.sh`. As in the SDK
examples, HandyROM reads the assembler output directly; no conversion is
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

The guard before it is `cmpi.l #500,lines / ble.b skip`; `patch-asm.py`
turns the `ble.b` (6F 2C) into `bra.b` (60 2C) at file offset `0xA9E`, so
the statistic is never printed. Nothing else changes. `run-handy.sh` applies
the patch to a copy in `build/asm-vamos`; the original `asm` stays pristine.

### Installing vamos

```bash
pip install amitools machine68k greenlet     # (--break-system-packages on Debian/Ubuntu python)
```

or use the dev container feature `.devcontainer/features/vamos`.

## Python tools (`tools/lynx`)

| Script | Role |
| --- | --- |
| `m10toasm.py` | MACRO-10 → HandyAsm translator ([translation.md](translation.md)) |
| `mkfont.py` | Generates `src/font4x6.src` from ASCII art glyph definitions |
| `mktitle.py` | Drew the original boot screen and its IFF files in `art/boot`; not used by the build ([cartridge.md](cartridge.md#artwork-for-deluxe-paint)). `test_mktitle.py` checks its sprite packer |
| `epyxbin.py` | Reader/writer for HandyAsm's `.bin` object format |
| `mklynx.py` | `romdir` (buildchk), `encrypt` (premod/RSA/postmod/buildrom), `lnx` header |
| `lynxcrypt.py` | The Epyx cartridge security algorithms (hash, difference coding, RSA with the private key); `python3 lynxcrypt.py <handy-encryption/example/complete>` runs a self test against the original tool outputs |
| `sym2txt.py` | HandyAsm binary symbol file → `NAME EQU $ADDR` text for Gearlynx |
| `glmcp.py` | Gearlynx MCP (HTTP) client used for headless testing |
| `simbasic.py` + `sim/sim.src` | py65 harness running the translated BASIC with host stdio ([testing.md](testing.md)) |
| `patch-asm.py` | HandyAsm patch described above |
| `mkadf.sh` | Makes `build/basic.adf`, an Amiga floppy image with the `art` and `src` folders and an empty `build` (needs `xdftool` from amitools) |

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
terminated by an empty name. `sym2txt.py` converts it; Gearlynx loads the
text file automatically when it is named like the ROM (`basic.sym` next to
`basic.lnx`).

## Build steps (`build.sh`)

1. `m10toasm.py` generates `src/m6502.src` and
   `src/m6502-nodisk.src` (the latter with `--define DISKO=0`)
2. `mkfont.py src/font4x6.src`
3. HandyAsm `basic.src` → `build/basic.bin`, `.lst`, `.hsym` (+ `sym2txt.py` → `.sym`)
4. HandyAsm `title.src` (with `sprites/boottitle.src` and `sprites/bootpal.src`) → `build/title.bin`
5. HandyROM `src/basic.hsf` → `build/basic.rom`
6. `mklynx.py romdir` → `build/boot/{romsize.i,romdir.i,checkstring.src}`; HandyAsm `boot.src` → `boot.bin`, `boot2.bin`
7. `mklynx.py encrypt` → `build/basic_enc.rom`; `mklynx.py lnx` → `build/basic.lnx`
