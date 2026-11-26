# Known limitations and future work

## Limitations of this initial version

- **No LOAD/SAVE.** `DISKO=0`; programs live in RAM only. Pasting a listing
  into the terminal is the way to load one, `LIST` with terminal capture the
  way to save one.
- **Half duplex serial.** Typing while BASIC prints corrupts both directions
  (inherent to ComLynx; the same happens between two Lynxes).
- **Pasting speed.** The 256 byte receive buffer absorbs bursts, but a long
  paste without inter-line delay will overflow while BASIC inserts lines
  (`RxOvf` counts drops; it is not reported anywhere yet).
- **Upper case only input.** Lower case letters are converted on input,
  including inside strings typed at `INPUT`. (`GET` returns raw characters.)
- **Title screen is a flat colour**; no artwork.
- **Not yet verified on real hardware** — only in Gearlynx (which models the
  ComLynx wire, the boot ROM and the Epyx boot block faithfully) and the
  py65 simulator.
- Boot takes several seconds (Epyx boot block hashing the ROM), like a
  commercial cartridge.

## Ideas

- **LOAD/SAVE over the serial line**: set `DISKO=1` and implement `LOAD`/
  `SAVE` in the driver (the dispatch table then references external
  `LOAD`/`SAVE` labels for `REALIO ∉ {0,2,3,5}`). SAVE could emit the
  tokenised program (or a `LIST`) framed for capture; LOAD could accept
  pasted text with flow control (XON/XOFF).
- **Flow control**: send XOFF when the ring buffer is nearly full and XON
  when drained, so terminal pastes of any size work.
- **Status line** on the LCD (baud, RX overflows, free memory).
- **On-screen keyboard**: a shift/lower case page and a short click on key
  presses.
- **Break during `INPUT`**: Option 2 only acts at statement boundaries;
  while `INPUT` waits, BASIC's own way out is an empty line.
- **62500 baud** option selectable by holding a button at start-up.
- **Lynx specific statements/functions** through `USR()`/`POKE` helpers:
  joystick reading (`PEEK(64688)` works already since `JOYSTICK` is memory
  mapped), sound, palette.
- **Title artwork** rendered with `handypic`/`handycraft` from the kit.
- **Shrink `ROMLOC`**: the driver ends at `$08E1`; `ROMLOC=$0A00` would
  give BASIC programs another 1.5 KB.
- **Automated regression**: a `pytest` that assembles, runs the py65
  harness with canned programs, and (when Gearlynx and the boot ROM are
  present) boots the `.lnx` and compares debug output.
