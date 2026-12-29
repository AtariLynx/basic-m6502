# Games for Lynx BASIC

## METEOR RUN

Fly through a meteor storm. Dodging a meteor scores 1, shooting one scores
10; every 8 hits the storm gets faster. You have three ships.

| Button | |
| --- | --- |
| D-pad | fly (the green sight shows where a shot goes) |
| A | start, fire |
| B | quit to BASIC (on the title screen) |
| Option 1 | pause; the on-screen keyboard's BREAK key stops the program |

### Load it into a Lynx

Needs the BASIC cartridge (a build with the serial driver, which is the
default) and a ComLynx serial cable, see [testing.md](../docs/testing.md).
With BASIC at its `OK` prompt and no terminal program using the port:

```bash
pip install pyserial
python3 tools/lynx/lynxtape.py -p /dev/ttyUSB0 load games/meteor.tap
```

The tool types `LOAD` for you, so do not type it on the Lynx. After about 10
seconds the Lynx shows `LOADED`. Type `RUN` (Option 1 shows the keyboard).
Drawing the sprites takes another 8 seconds.

In Gearlynx, started with `--mcp-http`:

```bash
python3 tools/lynx/glmcp.py load games/meteor.tap
```

### Change it

`LIST` and edit it on the Lynx and `SAVE` it with `lynxtape.py save`, or edit
`meteor.bas` and make a new tape:

```bash
python3 tools/lynx/mktap.py games/meteor.bas
```

The sprites are pictures in the `DATA` lines from 3100 on (`.` is clear, `1`
to `3` are the colors listed in line 3500).

### How it works

The game is BASIC. Its only machine code, 99 bytes in `DATA`, is called with
`USR(0)` once per picture: it waits for the vertical blank, starts Suzy, and
notes where everything was drawn so the next call can erase it.

| BASIC | Lynx |
| --- | --- |
| `POKE` into sprite control blocks | Suzy draws and scales the meteors, ship and stars |
| `POKE FI,144:U=USR(0)` | one stretched sprite clears the screen |
| `PEEK(64688)` | joypad and buttons |
| `POKE 64800`… | Mikey audio: laser (channel 0), explosions (channel 1) |
| `POKE 64928`…, `64944`… | palette: colors, twinkling stars, red flash |
| `POKE 176,x:POKE 177,y` | text cursor of the LCD console |
| `POKE 192,128` | text to the LCD only, not to the serial port |

`POKE 63,0:POKE 64,214:CLEAR` keeps BASIC below `$D600`; the sprites and
control blocks live from there to the display buffer. The addresses 176 to
194 are driver variables (`build/basic.sym`): a build with other drivers or
new variables may move them.
