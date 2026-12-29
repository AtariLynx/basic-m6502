# Insights

Things learned while doing the port that are worth keeping.

## About the BASIC source

- **MACRO-10 symbols are 6 characters.** `ADR(RESTORE-1)` refers to the
  label `RESTOR`. Any translator must truncate identifiers or it will
  report undefined symbols.
- **`RADIX 8` covers the whole math package** (from "FLOATING POINT MATH
  PACKAGE CONFIGURATION" to `INIT`). Every bare literal there is octal;
  three expressions (`8*ADDPRC+230`) mix a decimal `8` (MACRO-10 treats a
  literal with 8/9 as decimal) with octal `230`.
- **INCHR has no character fetch in the generic configuration.** Each
  platform inlines its own (`JSR CQINCH` for Commodore, `LDA $C000` for
  Apple, …). For a new target you must add one.
- **ISCNTC falls through into STOP.** The Apple version ends with
  `CMPI $83` and physically precedes `STOP:`; the flags decide between
  "break" (Z=1,C=1) and "return" (`STOPC: BNE CONTRT`). An external `ISCNTC`
  must `CMP #3` and `JMP STOP` to get the same effect, and should *peek*
  (not consume) non-control-C keys, as the Apple driver does.
- **BASIC does not echo.** Typed characters are echoed by the host
  (KIM monitor, Apple `RDKEY`). The driver must echo in `INCHR`, but not CR:
  BASIC prints its own CR/LF after the line.
- **Break = control-C in `ISCNTC`, nothing else.** MS BASIC has no other
  break hook; `INLIN` drops ^C (`CMP #32 / BCC INLINC`), so a break can only
  happen between statements. `STOP` expects to be entered from `ISCNTC`
  (it pops `NEWSTT`'s return address), never from inside `INCHR`.
- **The `JOY_` equates assume `LEFTHAND`.** `harddefs.i` defines
  `JOY_DOWN=$80`, `JOY_UP=$40`, `JOY_RIGHT=$20`, `JOY_LEFT=$10`. Those are
  only right when `SPRSYS` has `LEFTHAND` set, which the SDK's `INITSYS`
  macro does ("the equates have been defined to prefer this"). Without it
  both axes are mirrored. The boot ROM does not set it; write it yourself.
- **On ComLynx the terminal sees its own keystrokes.** TX and RX share one
  wire, so every byte the terminal sends is also received by the terminal.
  Echoing serial input back over serial doubles it; the driver echoes serial
  input only on the LCD/debugger, and on-screen keyboard input (which the
  terminal never saw) on all three. Lower case typed on the terminal stays lower case
  there, although BASIC receives upper case.
- **`MEMORY SIZE?` with an empty answer probes RAM upward** by writing
  `$55`/`$AA` — fatal on memory mapped hardware. Answer it.
- **`ROMSW=1` still has page zero code and data** (`JMP INIT`, `CHRGET`,
  `RNDX`), duplicates of what `INIT` writes. HandyROM would load the file at
  `$0000` because of them, so the translator turns them into `.DS`, which
  writes no bytes. The SDK's `BEGIN_ZPAGE` blocks also contain only `.DS`.
- **`BUFPAG≠0` needs `STKEND=507`** so the stack does not collide with the
  `BUF-4..BUF-1` bytes `INIT` writes.
- **LOAD/SAVE do not exist with `DISKO=0`** — the reserved words are not even
  in the token list (`LOAD` parses as the variable `LO` and gives
  `?SN ERROR`). The `ADR(511)` placeholders in the dispatch table are inside
  `IFN DISKO` too.
- **`DISKO=1` needs a platform.** There is no generic LOAD/SAVE code, and for
  a new `REALIO` value the dispatch table gets both the `LOAD`/`SAVE`
  entries and the two `ADR(511)` placeholders, which misaligns every later
  statement. Pick one platform's code (the Lynx takes the Apple's).
- **`PUSHF` returns with `INC INDEX1`, low byte only.** A `JSR PUSHF` or
  `JSR PUSHF1` whose return address ends in `$FF` returns 256 bytes short.
  Any change of code size before `FRMEVL` can trigger it; the symptom is
  `?SN ERROR` for every binary operator (`2+3`) and silent failures of
  `SGN`, `ABS`, …, while `LIST`, `PRINT "text"` and `FOR` still work.
- **Adding code can make a "working" translation fail.** The py65 harness
  passed while the Lynx build failed: the harness defines `A1L`/`A2L`
  before `m6502.src`, so `STA A1L` assembles to 2 bytes there and to 3
  bytes (forward reference, absolute) in `basic.src`. Four bytes of
  difference moved `JSR PUSHF1` onto `$xxFD`.
- **The Apple LOAD prints `LOADED` without CR LF** and goes to `MAIN`, not
  `READY`, so no `OK` follows; the Gearlynx debug mirror (flushed on LF)
  shows `LOADED` only together with the next line.
- The dispatch table trick `XWD ^O1000,^O251` emits an `LDA #` opcode so the
  following `TYA` becomes its operand; `SKIP1`/`SKIP2` emit `BIT` opcodes
  for the same purpose. A byte-level translation must keep these.

## About the Lynx hardware

- **ComLynx loops back.** The UART receives everything it transmits (single
  open collector wire). Discard the echo or your input buffer fills with
  your own output. Gearlynx models this faithfully.
- **Timer 4 doubles as the UART interrupt.** Its interrupt bit in
  `INTSET`/`INTRST` is the UART's; never enable the timer's own interrupt.
  `baud = 1 MHz / (TIM4BKUP+1) / 8`; backup 12 → 9615 baud.
- **UART interrupts are level sensitive** (documented in the hardware
  manual as a design error): read `SERDAT` before acknowledging in `INTRST`,
  otherwise the interrupt re-asserts immediately.
- **`TXOPEN` must always be set** (hardware powers up driving the line TTL
  high). The boot block sets it early for the same reason.
- **11 bit frames, always.** With `PAREN=0` the 9th bit is the `PAREVEN`
  value; it is set to 1, a mark bit, so the terminal must use 8M1 (8N2
  happens to match). An 8N1 terminal works for single keys but garbles
  back to back characters: its next start bit falls in the Lynx's 9th bit.
- **Display**: 80 bytes per line, left pixel in the high nibble, `DISPADR`
  = first byte of the buffer for a non flipped display, `DISPCTL=$0D`.
  Timer 0 (`$9E`/`$18`) and timer 2 (`$68`/`$1F`, linked) provide HBLANK/VBLANK
  timing; `PBKUP=$29`.
- **`MAPCTL=$0C`** keeps Suzy and Mikey mapped and puts RAM in the ROM and
  vector space so the IRQ vector at `$FFFE` can be set.
- **Boot constraints**: file 1 (code) must load at or above `$0400`, file 0
  (boot screen) at or above `$2400`; the loader's own code and the Suzy
  rendered boot screen occupy `$0200`–`$23FF` while loading.

## About the tools

- HandyAsm's `.bin` format: `01 lo hi` origin, `12 lo hi data…` block,
  `03 lo hi` run address, `00` end. Its `.sym` file is name‑terminated
  records with a 16 bit value.
- HandyAsm 1.12 includes a raw binary file with `.PC <filename>`; `.PD`
  merges a HandyAsm `.bin` file. The 1.3.2 manual describes the two the
  other way around. `.PC` does not complain about a `.bin` file: its record
  headers silently end up in the output.
- HandyAsm macro arguments: `?0`…`?f`; `??` is a unique string; arguments
  containing commas must be quoted. Local labels are `.0`–`.FF` and are
  cleared by every global label.
- HandyAsm one-pass behaviour: `.OR`/`.DS`/`.ALIGN` need resolvable
  expressions; `.EQ` may reference forward labels; `#IF` needs resolvable
  operands. Operands must not contain spaces (so `' '` is written as `32`).
- `#IF cond` / `.ECHO` / referencing an undefined symbol is a convenient
  way to make the assembler fail on layout violations (there is no `.ERROR`).
- `+DNAME` defines `NAME` as -1, not 1; use `+DNAME=1` for symbols that are
  added or compared in `#IF`. An undefined symbol in `#IF` is an error.
- HandyROM parses `cartdefs.i` itself and understands `.EQU` lines only.
- vamos: volumes are `-V name:/path`, `--cwd volume:`; AmigaDOS paths in
  `.IN` directives work (`6502:include/harddefs.i`). Interrupt servers are
  never run (hence the HandyAsm patch).
- Gearlynx MCP over HTTP needs the `MCP-Protocol-Version` header on every
  request after `initialize`; `read_memory`/`write_memory` take
  `area` (0 = RAM), `offset` (hex string) and `size` / `bytes` ("A9 00").
  Debug output lines are available with `get_trace_log` after
  `set_trace_log {"enabled":true,"filters":["debug.messages"],"debug_output":true}`.

## About the Epyx security

- The boot ROM decrypts two frames (3 and 5 blocks of 51 bytes) into
  `$0200` and `$0300`; the plaintext is a running sum, so each frame's last
  plaintext byte must be 0 (checksum).
- The published Epyx private exponent works: `pow(m, d, N)` reproduces
  `output1`/`output2` of the encryption kit byte for byte, and the whole
  chain reproduces `mandel.rom` from `mandel_unecnrypted.rom`.
- The boot block's hash covers the entire cartridge (sampled); the title
  screen is on display for the few seconds it takes. Any change to the ROM
  contents requires re-encryption.
