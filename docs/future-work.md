# Known limitations and future work

## Limitations of this initial version

- **LOAD/SAVE without names.** One program per tape file, as on the Apple
  II; the host tool picks the file. Tapes hold tokenised BASIC and only load
  into a build with the same token table. `LOAD` does not check the size
  against `MEMSIZ` (a tape from this build always fits). LOAD/SAVE over
  the serial line is not yet tried on hardware.
- **GameDrive: one fixed file, not tried on hardware.** LOAD/SAVE use
  `/BASIC.TAP`, which must be created on the card beforehand (the
  cartridge cannot create files). Verified only against Gearlynx's
  GameDrive emulation; open on real hardware: the LNX header value the
  firmware wants (`$40` is Gearlynx's reading), whether the 10 frame open
  probe is long enough for the card, and the transfer speed.
- **Half duplex serial.** Typing while BASIC prints corrupts both directions
  (inherent to ComLynx; the same happens between two Lynxes).
- **Pasting speed.** The 256 byte receive buffer absorbs bursts, but a long
  paste without inter-line delay will overflow while BASIC inserts lines
  (`RxOvf` counts drops; it is not reported anywhere yet).
- **Upper case only input.** Lower case letters are converted on input,
  including inside strings typed at `INPUT`. (`GET` returns raw characters.)
- **Not yet verified on real hardware** — only in Gearlynx (which models the
  ComLynx wire, the boot ROM and the Epyx boot block faithfully) and the
  py65 simulator.
- Boot takes several seconds (Epyx boot block hashing the ROM), like a
  commercial cartridge.

## Ideas

- **Save/load menu on Option 2** (the button is reserved for it): pick
  LOAD or SAVE without typing, e.g. with the on-screen keyboard hidden.
  With a GameDrive it could also list the card's `.TAP` files
  (LynxGDLib's open/read directory commands) and pick one instead of the
  fixed `/BASIC.TAP`.
- **Pasting with a line handshake**: XON/XOFF does not work reliably on the
  half duplex wire (the Lynx cannot send XOFF while the terminal sends), so
  large pastes would need the sender to wait for each line's echo or
  prompt, as terminal programs' "wait for echo" options do.
- **Status line** on the LCD (baud, RX overflows, free memory).
- **On-screen keyboard**: a shift/lower case page and a short click on key
  presses.
- **Break during `INPUT`**: the BREAK key only acts at statement boundaries;
  while `INPUT` waits, BASIC's own way out is an empty line.
- **62500 baud** option selectable by holding a button at start-up; it
  would cut a full memory LOAD from ≈ 50 s to ≈ 8 s (the receive loop is
  fast enough, see decisions D21).
- **Lynx specific statements/functions** through `USR()`/`POKE` helpers:
  joystick reading (`PEEK(64688)` works already since `JOYSTICK` is memory
  mapped), sound, palette.
- **Packed boot screen**: the boot screen (file 0) is a literal 4-bpp
  sprite of 8424 bytes. A packed (run length encoded) sprite, as
  `handypic` from the kit produces, would shrink it to a fraction of that
  in ROM; the picture is mostly flat board green.
- **Boot screen from an image file**: `mktitle.py` draws the picture in
  code. Accepting a 160×102 PNG (quantised to 16 colours) would make it
  easier to change the artwork without editing Python.
- **Shrink `ROMLOC`**: the driver ends at `$0B03`; `ROMLOC=$0C00` would
  give BASIC programs another 1 KB.
- **Automated regression**: a `pytest` that assembles, runs the py65
  harness with canned programs, and (when Gearlynx and the boot ROM are
  present) boots the `.lnx` and compares debug output.
