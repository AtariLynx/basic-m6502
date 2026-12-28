# Translating `m6502.asm` to HandyAsm

`m6502.asm` is written for DEC's MACRO-10 assembler running on a PDP-10,
together with a "universal" definition file (`SEARCH M6502`) that defined the
6502 instruction set as macros. HandyAsm cannot read any of that, so
`tools/lynx/m10toasm.py` performs a mechanical translation. This page
explains the rules. The cartridge build generates `build/m6502-full.src`;
the simulator generates its own `build/m6502-sim.src`. The checked-in
`src/m6502.src` is a reference translation and is not overwritten by either
build.

## Source constructs and their translation

| MACRO-10 | Meaning | HandyAsm output |
| --- | --- | --- |
| `IFE expr,<…>` / `IFN expr,<…>` | assemble if expr = 0 / ≠ 0 | evaluated by the translator; only the live branch is emitted |
| `IFDEF sym,<…>` / `IFNDEF` | symbol defined? | evaluated (labels and equates are both "defined") |
| `IF1,<…>` / `IF2,<…>` | pass 1 / pass 2 only | `IF1` taken (contains only `PRINTX` messages, dropped), `IF2` dropped (`PURGE`) |
| `DEFINE name(args),<…>` | macro definition | dropped; equivalent `#MACRO`s are emitted once at the top (see below) |
| `REPEAT n,<…>` | repeat block | body emitted n times |
| `COMMENT x … x` | block comment | `*` comment lines |
| `PAGE`, `SUBTTL`, `TITLE`, `SEARCH`, `SALL`, `XLIST`, `LIST`, `.XCREF`, `.CREF`, `PRINTX`, `PURGE`, `END` | listing/assembler control | comments |
| `RADIX 8` / `RADIX 10` | numeric base for literals | tracked by the translator; literals are converted |
| `ORG n` | set location | `.OR n` |
| `BLOCK n` | reserve | `.DS n` |
| `EXP a,b` | words (here: bytes) | `.BY a,b` |
| `XWD l,r` | two half words | `.BY r` (only the right half is a 6502 byte; used for the `BIT` skip tricks and the `LDA #` trick in READ) |
| bare `123` or `"P"` or `SYMBOL` on a line | data byte | `.BY …` |
| `ADR(x)` | 16 bit address, low byte first | `ADR x` macro → `.WO x` |
| `DT"text"` | ASCII bytes | `.AS "text"` |
| `DC"text"` | ASCII, last byte with bit 7 set | `.AT "text"` |
| `DCI"text"` / `DCE"text"` | `DC` plus `Q=Q+1` / `Q=Q+2` (token and error numbering) | `.AT "text"`; `Q` is tracked and `TOKEN==Q` equates get their numeric value |
| `SYM==expr`, `SYM=expr` | equate (redefinable) | `.EQ`, or `.SE` if the symbol is assigned more than once (`KIMROM`, `BUFOFS`) |
| `LABEL:` / `LABEL::` | label (`::` = global) | `LABEL` in column 1 |
| `^O377`, `^D256`, `^B101` | octal/decimal/binary literal | `$FF`, `256`, `5` |
| `"A"` | character constant | `'A'` for letters and digits, numeric otherwise (`" "` → `32`, so operands never contain spaces) |
| `<expr>` | grouping | `{expr}` |
| `!` | inclusive OR | `\|` |
| `.` | current location | `*` |
| `A,` (e.g. `LSR A,`) | accumulator mode | `LSR A` |
| `OP addr,X,` | indexed, trailing comma | `OP addr,X` |
| `LDAI x` … (`I` suffix) | immediate | `LDA #x` |
| `LDADY x` … (`DY` suffix) | (zero page),Y | `LDA (x),Y` |
| `JMPD x` | indirect jump | `JMP (x)` |
| `BCCA`, `BEQA`, … | "branch always" aliases | `BCC`, `BEQ`, … |

### Helper macros

The source defines 30 helper macros (`LDWD`, `LDWDI`, `STWD`, `PSHWD`,
`PULWD`, `JEQ`, `JNE`, `SYNCHK`, `CLR`, `COM`, `ACRLF`, `SKIP1/2`, …). They
are reproduced as HandyAsm `#MACRO` definitions at the top of `m6502.src`,
so the body of the interpreter still reads `LDWDI FHALF` / `STWD TXTPTR`
as in the original. HandyAsm macro arguments are `?0`; `#<{?0}` and
`#>{?0}` give the low/high byte.

### Symbols are 6 characters

MACRO-10 symbols are significant to 6 characters (RADIX-50). The source
relies on it: the dispatch table says `ADR(RESTORE-1)` while the routine is
labelled `RESTOR:`. The translator truncates every identifier to 6
characters, which reproduces MACRO-10's view exactly.

### Octal radix in the math package

`RADIX 8` is in force from the floating point package to `INIT`, so the
constant tables (`201 000 000 000` = 1.0) are octal and are emitted as hex
(`$81,$00,$00,$00`). A literal containing 8 or 9 under radix 8 is decimal in
MACRO-10 (there are three: `8*ADDPRC+230`), and the translator warns about
each.

### Case

Pseudo-ops and symbols are case insensitive in MACRO-10 (`ife addprc,<`
appears in lower case). The translator upper-cases everything outside
string literals.

### Conditional nesting

Conditional bodies are delimited by `<…>` that can span lines, nest, close
several levels on one line (`>>>>`), sit on the same line as a label
(`NEWSTT: IFN REALIO,<`) or in the middle of a line (`IFE REALIO-2,<SKIP2>`),
and the condition itself may contain brackets
(`IFN <<BUF+BUFLEN>/256>-<<BUF-1>/256>,<`). Expression grouping uses the
same brackets. The scanner tracks bracket depth per line, distinguishes
conditional openers (keyword … `,<`) from grouping, and skips quoted
strings — the `DEFINE DT` body contains a lone `"` inside `<">` which is
neutralised first.

## The Lynx configuration (`REALIO=6`)

The translator applies these overrides to the switch assignments at the top
of the source (each is marked `(LYNX: WAS …)` in the output):
`REALIO=6`, `ROMSW=1`, `STKEND=507`, `BUFPAG=2`, `BUFLEN=160`, `LINLEN=80`,
`ROMLOC=$1000`, `DISKO=1`, plus `BUF .EQ BUFPAG*256` which the original only defines
inside platform blocks. `RAMLOC` is suppressed and provided by `basic.src`
as the first page after `LASTWR`. The rationale is in
[decisions.md](decisions.md#d5--basic-configuration-realio6-rom-style-build).

Two insertions are made in the body, both tagged `;LYNX:`:

- `INCHR:` → `JSR CQINCH` (the Commodore build's name for "get a character
  from the system"). Without it the generic configuration's `INCHR` would
  only contain the control-O handling.
- `ZPEND .EQ *` before `ORG 255`, the end of BASIC's page zero.

### LOAD and SAVE: the Apple II code

The generic configuration has no LOAD/SAVE body, so the Lynx uses the Apple
II's ([decisions.md](decisions.md#d19--load-and-save-are-the-apple-ii-ones-the-driver-is-the-cassette-user)).
Two rules in the translator (`LYNX_APPLE_IO`) do it without touching
`m6502.asm`:

- Inside an `IFN DISKO` body and in the section `SUBTTL LOAD AND SAVE
  SUBROUTINES` (up to the next `SUBTTL`), conditionals that mention
  `REALIO` are evaluated with `REALIO=4`. This selects `ADR(LOAD-1)`,
  `ADR(SAVE-1)` in the dispatch table, drops the `ADR(511)` placeholders
  (with `REALIO=6` both blocks would be true: four addresses for two
  keywords), and emits the Apple `SAVE`, `LOAD`, `VARTIO`, `PROGIO`.
- In that section the Apple monitor's page zero addresses `^O74` (`A1L`,
  `$3C`) and `^O76` (`A2L`, `$3E`) become the symbols `A1L`/`A2L`, defined
  by the driver; each such line is tagged `(LYNX: WAS ^O74)`.

`CQCOUT`/`CQCSIN` are only defined in the Apple configuration block, which
is still skipped, so they become external symbols the driver provides.
To generate an interpreter without these commands and hooks, pass
`--define DISKO=0` to the translator. The Lynx build generates both
variants; `basic.src` selects the no-LOAD/SAVE variant when neither the
`SERIAL` nor the `GAMEDRIVE` assembler symbol is 1.

### Page boundary guard for `JSR PUSHF`

`PUSHF` returns through its caller's return address + 1, incrementing only
the low byte. Every `JSR PUSHF`/`JSR PUSHF1` (`LYNX_PAGE_GUARD`) is
preceded by

```
	#IF <{*}=$FD		;LYNX: PUSHF INCREMENTS ONLY THE LOW BYTE OF THE
	NOP			;LYNX: RETURN ADDRESS, KEEP IT OFF $XXFF.
	#ENDIF
```

so the pushed return address never ends in `$FF`
([decisions.md](decisions.md#d23--guard-jsr-pushf-against-a-page-boundary)).

Symbols BASIC then needs from the driver: `OUTCH`, `CQINCH`, `ISCNTC`,
`CZGETL`, `RAMLOC`, `CQCOUT`, `CQCSIN`, `A1L`, `A2L`. Symbols the driver uses from BASIC: `INIT` (cold
start), `STOP` (control-C), `SCRTCH`, `ERRFIN`, `BRKTXT` (LOAD aborts),
`STKEND`, `LASTWR`, `ROMLOC`, `ZPEND`.

### Page zero is only reserved

`m6502.asm` has code and data in page zero (`JMP INIT` at `START`, the
`CHRGET` code, `RNDX`, constant bytes) even with `ROMSW=1`; on a real ROM
build they were simply not burned. `INIT` recreates what is needed at run
time (`MOVCHG` copies `CHRGET`…`RNDX+4` from `INITAT`, `START`/`RDYJSR`/
`USRPOK`/`ADRAYI`/`ADRGAY` are written explicitly).

HandyROM uses the lowest address in a `.bin` as the load address, which must
be `$0400`. With `ROMSW=1` the translator therefore replaces every page zero
statement that emits bytes by a `.DS` of the same size and keeps the original
in the comment:

```
CHRGET	.DS	2		;INCREMENT THE WHOLE TXTPTR. (LYNX: WAS INC CHRGET+7)
```

The labels keep their addresses, and `basic.bin` can go to HandyROM as it is.
It stops with an error for a statement whose size it cannot determine. With
`--define ROMSW=0` the code and data are kept: `INIT` does not copy them then.

## Validation

`tools/lynx/sim/sim.src` wraps its generated interpreter with trivial memory mapped I/O
and `tools/lynx/simbasic.py` runs it on py65 (65C02). Arithmetic, strings,
`FOR/NEXT`, `DEF FN`, `DIM`, errors, `LIST`, `RUN`, `GET`, control-C
and memory sizing all behaved as expected on the first assembly, which
is strong evidence that the translation is faithful.

```bash
tools/lynx/sim/build-sim.sh -i program.txt      # see testing.md
```

## Output size

`m6502.src` assembles to 8354 bytes at `$1000`–`$30A1`, no errors. LOAD/SAVE added 119 bytes
(keywords, dispatch entries, the Apple routines) and the `PUSHF` guard
currently one `NOP`.
