# The Lynx driver (`src/basic.src`)

`basic.src` is the Lynx program. It follows the layout of the SDK examples
(header block, `.IN 6502:include/harddefs.i`, configuration equates, code
from `.OR`, system sources included at the end — here the BASIC interpreter
is included *before* the driver because the driver refers to BASIC's
equates). Existing serial, GameDrive and LCD routines and their variable
declarations are included from `src/drivers/`; shared hooks, initialization
and IRQ remain in `basic.src`. Feature variables use `.var` files, and
the LCD module contains its tables. It provides:

1. start-up and hardware initialisation,
2. the BASIC I/O hooks `OUTCH`, `CQINCH`, `ISCNTC`, `CZGETL`,
3. the ComLynx serial driver,
4. the LCD text console,
5. the Gearlynx debug output mirror and the debugger input mailbox
   (`MAILBOX` build switch),
6. the on-screen keyboard (`src/keyboard.src`, included by `basic.src`),
7. the "cassette" routines `CQCOUT`/`CQCSIN` behind BASIC's `SAVE`/`LOAD`.

## Selecting drivers

`./build.sh` enables all four drivers. To select a subset, pass only the
desired options, for example:

```sh
./build.sh --serial
./build.sh --lcd --keyboard --gamedrive
./build.sh --minimal
```

The options are `--serial`, `--lcd`, `--keyboard`, and `--gamedrive`.
`--minimal` selects none. (`--linked-title` selects a
[boot screen](cartridge.md#the-boot-screen), not a driver.) The keyboard requires LCD; the assembler rejects
keyboard without LCD. When assembling directly, set `SERIAL`, `LCD`,
`KEYBOARD`, and/or `GAMEDRIVE` to 1 using HandyAsm's `+D` option, for example
`+DSERIAL=1`. Omitted symbols default to 0, which disables the feature. A
bare `+DSERIAL` defines the symbol as -1 and is rejected.

The build generates both interpreter variants in `build/`; `basic.src`
selects the one with LOAD/SAVE when serial or GameDrive is enabled. With
neither transport, LOAD/SAVE and their hooks are omitted. GameDrive falls
back to serial when both are enabled; without serial, failure to open the
file reports `ERR`. Serial and LCD output are mirrored when both are
enabled. The debugger output mirror and the `MAILBOX` switch are independent
of these options. Without serial or keyboard, the default mailbox is the
only input after the startup answers; on real hardware that configuration
needs a debugger or another input integration. The minimal build retains
the fixed cartridge memory layout and is not yet a host embedding interface.

## Start-up (`Start`, at `$0400`)

The cartridge loader jumps to the load address of file 1, so `Start` is the
first byte of the image. It:

- sets `MAPCTL=$0C` (Suzy/Mikey mapped in, RAM in the ROM and vector spaces)
  and `SPRSYS=LEFTHAND`, copies the NMI/RESET/IRQ vectors (`Vectors`) to
  `$FFFA`,
- clears page zero,
- writes the Mikey set-up from a table of (register offset, value) pairs
  (`MikeyReg`/`MikeyVal`, `STA $FD00,Y`): the display timers (the boot ROM's
  values: timer 0 `$9E`, timer 2 `$68` with the vertical blank interrupt,
  `PBKUP=$29`), `DISPADR`, the UART baud timer and `SERCTL`, and finally
  `DISPCTL=$0D` (colour, 4 bpp, DMA on); then flushes `SERDAT`,
- loads the 32 palette registers and clears the console (`ClearAt`),
- pre-loads the mailbox with the answers to BASIC's start-up questions
  (`56319␍␍`, see [decisions.md](decisions.md#d6)); with `MAILBOX=0`
  `PeekChar` reads them straight from `AutoAnswer` (index `AutoIdx`,
  zero from the page zero clear),
- enables interrupts, prints the banner, and `JMP INIT`.

`INIT` never returns; it falls into BASIC's main loop after the sign-on.

## BASIC hooks

| Hook | Called from | Contract (as the KIM/Apple drivers of the original) |
| --- | --- | --- |
| `OUTCH` | `OUTDO` for every output character | A = character; preserve A, X, Y. Bit 7 is stripped (error codes end with a bit-7-set character). |
| `CQINCH` | `INCHR` ← `INLIN` (line input) | wait for a character, return it in A; preserve X (the line index) and Y |
| `ISCNTC` | `NEWSTT`, before every statement | if the BREAK key was pressed (`KbdBreak`) or a control-C is pending, consume it and jump into BASIC's `STOP` logic with Z=1, C=1 (exactly what the Apple II version does by falling through `CMPI $83` into `STOP:`); otherwise return |
| `CZGETL` | `GET` statement | return a pending character in A or 0, never wait, no echo |
| `CQCOUT` | `SAVE` (Apple II code) | write the record `A1L`…`A2L` (inclusive) to the tape (serial line or GameDrive); registers not preserved |
| `CQCSIN` | `LOAD` (Apple II code) | read a record into `A1L`…`A2L`; on BREAK or a checksum error it does not return |

`CQINCH` also implements the terminal conveniences: BS (`$08`) and DEL
(`$7F`) become BASIC's `_` delete character (echoed as `BS SPACE BS`),
lower case letters are converted to upper case (BASIC 1.1 keywords are upper
case only), and typed characters are echoed — MS BASIC expects the terminal
or system to echo; it only prints its own CR/LF after a line.

The echo depends on where the character came from (`PeekChar` sets bit 7 of
`InSrc` for serial input, clears it for mailbox and keyboard input). `OUTCH`
has one output path with three sinks; `OutMode` (normally 0) leaves some
out: bit 7 the serial port, bit 6 the LCD and debugger mirror. `BIT OutMode`
puts them in N and V. The echo is `OutMode = InSrc`, `JSR OUTCH`.

- **Serial input** is echoed only to the LCD and the debugger mirror. The terminal's TX and RX are on the same ComLynx
  wire, so it has already received — and displayed — its own character;
  sending it back would show it twice.
- **Mailbox input** is echoed everywhere, like `OUTCH`, since the terminal
  never saw it (this also shows the pre-answered start-up questions).
- **Delete** (`Rubout`): the LCD always gets `BS SPACE BS`. The terminal
  gets what completes the erase after what it already displayed of the key:
  `SPACE BS` after BS (its cursor already moved back), `BS SPACE BS` after
  DEL (usually not displayed), `BS BS SPACE SPACE BS BS SPACE BS` after a
  typed `_` (which printed itself). The three strings overlap in one table
  (`RubUL`, `RubAll`, `RubBS`), printed with `OutMode` $40 (serial only),
  then $80 (LCD and debugger only).

## Serial (ComLynx)

- **Baud**: timer 4 is the UART clock: `baud = 1 MHz / (TIM4BKUP+1) / 8`.
  `BAUD_BACKUP=12` → 9615 baud. Timer 4 must not have `ENABLE_INT`: its
  interrupt bit *is* the UART interrupt.
- **Format**: the Lynx always sends 11 bits. `SERCTL = TXOPEN+PAREVEN+RXINTEN`
  (`$45`): parity disabled, 9th bit = 1, a mark bit → terminal setting 8M1.
  8N1 garbles back to back characters (10 bit frames into an 11 bit receiver).
  `TXOPEN` must be set by all code (hardware powers up driving the line).
- **Transmit** (`SerPut`, preserves A): wait `TXRDY`, write `SERDAT`,
  then — because the wire loops every transmitted byte back into the
  receiver — wait for `RXRDY` (time-out ≈ 6 ms) and read `SERDAT` to discard
  the echo, all with interrupts disabled, then clear the UART error bits and
  the timer 4 interrupt flag.
- **Receive** (`IrqHandler`): `INTSET` is read once and pushed. On
  `SERIAL_INT` with `RXRDY`, `SERDAT` goes into the ring buffer at `$0300`
  (`RxHead`/`RxTail`, 255 bytes usable; when full the byte is dropped and
  `RxOvf` decremented), then `SERCTL` gets `RESETERR`. Finally everything
  that was pending is acknowledged with one write to `INTRST`. Both UART
  interrupts are level sensitive, so `SERDAT` is read *before* `INTRST` is
  written. Unexpected interrupts are acknowledged and ignored.

Collisions: ComLynx is half duplex. If the terminal sends while BASIC is
printing, both bytes are corrupted (as on any ComLynx link). Type while BASIC
is waiting for input.

## LOAD and SAVE

BASIC's `LOAD` and `SAVE` are the Apple II ones (see
[decisions.md](decisions.md#d19--load-and-save-are-the-apple-ii-ones-the-driver-is-the-cassette-user)):
they call the Apple monitor's cassette routines with the address range in
`A1L`/`A2L`, once for the 3 byte header at `POKER` (program size) and once
for the program `TXTTAB`…`VARTAB`. The driver implements those two routines
with the serial line as the tape:

```
record = SYN ($16)  bytes A1..A2  checksum ($FF XOR the bytes)

SAVE   ─► SYN size-lo size-hi x chk  SYN program… chk
```

- `CQCOUT`: `SerPut` the sync byte, every byte of the range (`LDA (A1L)`,
  `NxtA1`), then the checksum. `SerPut` already discards the loopback.
- `CQCSIN`: `TapeIn` until the sync byte (anything before it is skipped),
  then store and checksum every byte up to `A2L`, then compare the checksum.
- `NxtA1` is the Apple monitor's `NXTA1`: C=1 when A1 was the last address,
  then A1+1. It gives both loops the Apple's inclusive end.
- `TapeIn` is the input side: `KbdPoll`, discard any typed key (`KbdChar`)
  since keys are not tape data, abort on `KbdBreak`, else `GetChar` until a
  byte is there. `GetChar` serves the serial ring buffer, and the mailbox
  first when there is one, so `glmcp.py load` plays tapes into the emulator.
- `TapeBreak`/`TapeError`/`TapeAbort`: drain the line until it has been
  quiet for 6 frames (0.1 s, measured with `Frames`), `JSR SCRTCH` (BASIC's
  `NEW`: clears the incomplete program and resets the stack, returning to
  the caller) and `JMP ERRFIN` with `BRKTXT` (`BREAK`) or `TapeErrTxt`
  (`ERR`), which prints the message and goes to `OK`.

Throughput: see [decisions.md](decisions.md#d21--the-tape-uses-the-terminals-serial-paths-at-9600-baud-user).
`LOADED` (the Apple's message) has no CR LF, so `OK` does not follow it;
BASIC simply waits for the next line.

On the host: `tools/lynx/lynxtape.py save|load FILE` (hardware, pyserial),
`tools/lynx/glmcp.py save|load FILE` (Gearlynx).

### GameDrive (`/BASIC.TAP`)

On a RetroHQ Lynx GameDrive the tape is the file `/BASIC.TAP` on the
memory card (see [decisions.md](decisions.md#d24--the-gamedrives-memory-card-is-a-second-tape-file-basictap-user)).
The file holds the same bytes as a serial tape. It must exist and be large
enough (the cartridge cannot create files): `truncate -s 45056 BASIC.TAP`
on the card.

```
CQCOUT/CQCSIN ─► TapeRec  header record: GD_OPEN "/BASIC.TAP"  ─► result 0?  yes: TapeGD=$FF
                          each record:   GD_WRITE/GD_READ, length A2-A1+3
                 TapePut / TapeIn        bytes through GdPut / GdGet (or SerPut / GetChar)
                 TapeEnd                 command result; after the program: GD_CLOSE, result
```

- `GdPut`: wait for AUDIN (`IODAT` bit 4) low, `STA RCART_1`. `GdGet`: wait
  for AUDIN high, `LDA RCART_0`. Both wait in `GdWait` (at most `GdLimit`
  frames, `Frames` from the vertical blank interrupt).
- `TapeRec` decides per LOAD/SAVE: the header record (`A1L+1` = 0, `POKER`
  is in page zero) tries the open with `GdLimit=GD_PROBE` (10 frames). A
  time-out or a result other than 0 leaves `TapeGD` = 0: the serial line.
  Otherwise `GdLimit=GD_TIMEOUT` (60 frames) for the transfer.
- `TapePut` and `TapeIn` dispatch on `TapeGD` bit 7. On the GameDrive
  `TapeIn` does not poll the keyboard: a transfer takes well under a second.
- `TapeEnd` returns A = 0 when the result (and the close) was `FR_OK` and
  no wait timed out. `CQCSIN` ORs in the checksum difference and goes to
  `TapeError`; `CQCOUT` goes to `SaveError`, which keeps the program.
- The LNX header has the GameDrive flag (byte 60 = `$40`, see
  [cartridge.md](cartridge.md#output-files)); without it the cartridge does
  not answer and every LOAD/SAVE falls back to the serial line after the
  10 frame probe.

## LCD console

- 160×102 pixels, 4 bits per pixel (80 bytes per line), single buffer at
  `$DC00`, `DISPADR` points at its first byte (non flipped display).
- 3×5 glyphs in a 4×6 cell: 40 columns × 17 rows. The font
  (`src/font4x6.src`, generated by `tools/lynx/mkfont.py`) is stored as
  three planes of 100 bytes (`Font01`, `Font23`, `Font45`: two 4-pixel rows
  per byte), so `ConDrawAt` fetches with `LDA FontNN-FONT_FIRST,X`, X = the
  character code: no multiply, no pointer. A 4 pixel row is exactly 2
  display bytes, so glyphs are drawn with a 16 entry expansion table and no
  shifting; the next pixel row is Y+80 (`TYA / ADC #79 / TAY`, the high
  byte of `ConPtr` bumped on carry). Row addresses come from `RowLo`/`RowHi`.
- `ConDraw` draws at the cursor, `ConDrawAt` at column X, row Y (the
  keyboard uses it, so it never touches `ConX`/`ConY`). `CursorOn` and
  `CursorOff` share one body with the `.BY $2C` (BIT abs) skip, the same
  trick as `SKIP2` in `m6502.src`.
- `ConPut` handles CR (column 0), LF (`ConNewline`, scrolls when the cursor
  passes row `ConRows`-1), BS, ignores other control characters, and wraps
  lazily after 40 characters.
- `ConScroll` moves rows 1..`ConRows`-1 up one row (`CopyRow`, 480 bytes per
  row) and clears row `ConRows`-1 (`ClearRows`). `ConRows` is 17 normally
  and 11 while the on-screen keyboard is shown, so the keyboard below is
  never scrolled.
- `ConDraw` draws inverted when `ConInv=$0F`: the nibble pattern is EORed
  before expansion. The 4×6 cell includes its spacing, so adjacent inverted
  cells form a solid bar (used for the selected key).
- A block cursor (glyph 127) is shown while waiting for input. Glyphs
  128–131 are the keyboard's SPACE, DELETE, RETURN and BREAK key symbols;
  BASIC never prints them (`OUTCH` strips bit 7).
- Palette: colour 0 dark blue background, colour 1 white text.

## On-screen keyboard (`src/keyboard.src`)

For use without a terminal. Inspired by the 8bit-Unity Lynx soft keyboard
(`unity/targets/lynx/keyboard.c`: a 13×4 grid, D-pad cursor, A types, B
deletes), but drawn with the console's own font into the display buffer
instead of with Suzy sprites.

```
 row 10  OK                              ← console ends here (ConRows = 11)
 row 11         A:TYPE  B:DELETE  OPT1:HIDE
 row 12   1  2  3  4  5  6  7  8  9  0  -  +  =
 row 13   Q  W  E  R  T  Y  U  I  O  P  (  )  *
 row 14   A  S  D  F  G  H  J  K  L  :  ;  "  $
 row 15   Z  X  C  V  B  N  M  ,  .  /  ?  ^  '
 row 16   !  #  %  &  <  >  @  [  ]  ␣  ←  ↵  ✕   (space, delete, return, break)
```

- **Option 1** toggles it (`KbdToggle`). `KbdShow` first scrolls the
  console until the cursor row is above row 11, so the line being typed
  stays visible, then sets `ConRows = 11` and draws the help line and the
  keys. `KbdHide` clears rows 11–16 and restores `ConRows = 17`.
- **D-pad** moves the selection with wrap-around at the edges, auto-repeat
  after 18 frames, then every 5 frames. Only the old and the new key are
  redrawn. Each key is 3 columns (" X "); the selected one is inverted
  (`KbdDrawSel` sets `ConInv` around `KbdDrawKey`). A key's glyph is
  `KbdGlyphs[KbdRowBase[row] + column]`.
- **A** types the selected key, **B** is a delete shortcut (BS, which
  `CQINCH` turns into BASIC's `_`).
- The keyboard's **BREAK** key breaks a running program, see below.
  Option 2 no longer breaks; it is reserved for the save/load menu.
- **Timing**: the vertical blank interrupt (timer 2, `ENABLE_INT` added to
  the display timer set-up) increments `Frames`. `KbdPoll` samples
  `JOYSTICK` once when `Frames` has changed, computes the newly pressed
  buttons with `TRB` (`KbdEdge` = now AND NOT last frame), and acts on them. It preserves X and Y.
- **Where it is polled**: `CQINCH` (while waiting for a key), `CZGETL`
  (`GET`) and `ISCNTC` (before every statement, so Option 1 and BREAK work
  while a program runs). Not in `GetChar`/`PeekChar` themselves, so a
  peek and the following get always see the same character.
- **Input path**: the typed key is left in `KbdChar`, the lowest priority
  source of `GetChar` (after the mailbox and the serial buffer). It clears
  `InSrc`, so the echo also goes to the serial port: a connected terminal
  shows what was typed on the Lynx.
- **Break**: MS BASIC's only break mechanism is control-C seen by
  `ISCNTC` before a statement: it jumps to `STOP` with Z=1, C=1, which
  prints `BREAK IN nnn`, saves the position for `CONT` and returns to `OK`.
  The BREAK key sets `KbdBreak`; `ISCNTC` tests and clears it
  with one `TRB` before it peeks at the input buffers and then takes exactly that path. A flag
  rather than a queued ^C because `ISCNTC` only looks at the *first*
  pending character, so a stray byte in the serial buffer would hide it.
  `CQINCH` clears the flag while it waits for input: at the `OK` prompt or
  in `INPUT` there is no statement boundary to break at (`INLIN` ignores
  ^C too), and a stale flag would otherwise stop the next `RUN` at once.
- **Joypad orientation**: `Start` writes `LEFTHAND` to `SPRSYS` like the
  SDK's `INITSYS` macro; the `JOY_` equates of `harddefs.i` assume it (see
  [insights](insights.md)).

## Debugger integration

- **Output mirror**: `DbgPut` appends printable characters to Gearlynx's
  `$FDC1` and flushes with `$FDC0` on LF. The lines appear in the Trace
  Logger ("Debug Messages" filter) and over MCP `get_trace_log`. These
  addresses are unused Mikey space; writes are harmless on hardware.
- **Mailbox input** (only when `MAILBOX` is 1, the default): a debugger
  (Gearlynx MCP `write_memory`, Handebug) writes up to 80 bytes to
  `MAILBUF` (`$02A0`), zero to `MAILIDX` (`$02F1`) and the count to
  `MAILLEN` (`$02F0`). `GetChar` prefers the mailbox over the serial
  buffer; `MAILLEN` returns to 0 when it has been consumed. Any byte values
  work. `tools/lynx/glmcp.py type` and `load` do this. Set `MAILBOX .EQ 0`
  in `basic.src` for a build without it (32 bytes smaller).

## Register usage and zero page

Driver variables live at `ZPBASE=$B0`; the assembler aborts if BASIC's
`ZPEND` is above that, if the driver grows into `ROMLOC`, or if
`RAMLOC > MEMTOP`. `OUTCH`, `SerPut` and `DbgPut` preserve A, so a character
passes through all output sinks without a temporary. `GetChar` uses X and Y
(its only callers save them or reload them: `CQINCH`, `GET`, and `ISCNTC`
only on its way to `STOP`).

The driver aims for small, plain 65C02 code: table driven set-up, `BIT` to
test flag bytes through N/V and `BIT #` to test bits without losing A, `TRB`
to test and clear a flag at once, `INC A`, `STZ`, `PHX`/`PHY`, `BRA`,
fall-through instead of `JSR`/`RTS` pairs, and the `$2C` skip for two entry
points that differ in one load.
