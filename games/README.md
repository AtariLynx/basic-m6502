# Games for Lynx BASIC

| Game | Tape | |
| --- | --- | --- |
| [DEAD CENTER](#dead-center) | `deadcenter.tap` | zombies from all sides, you in the middle |
| [METEOR RUN](#meteor-run) | `meteor.tap` | fly and shoot through a meteor storm |

## Load a game into a Lynx

Needs the BASIC cartridge (a build with the serial driver, which is the
default) and a ComLynx serial cable, see [testing.md](../docs/testing.md).
With BASIC at its `OK` prompt and no terminal program using the port:

```bash
pip install pyserial
python3 tools/lynxtape.py -p /dev/ttyUSB0 load games/deadcenter.tap
```

The tool types `LOAD` for you, so do not type it on the Lynx. When the Lynx
shows `LOADED`, type `RUN` (Option 1 shows the keyboard). Setting up the
sprites takes about 8 seconds.

## Load a game into Gearlynx

Start Gearlynx with the cartridge and its MCP server, on the PC for example:

```powershell
C:\Gearlynx\Gearlynx.exe --mcp-http build\basic.lnx
```

In the dev container (Docker Desktop), once per terminal:

```bash
export GEARLYNX_MCP=http://host.docker.internal:7777/mcp
export GEARLYNX_MCP_HOST=127.0.0.1:7777
python3 tools/glmcp.py call debug_continue
```

Then, when BASIC shows `OK`:

```bash
python3 tools/glmcp.py load games/deadcenter.tap
python3 tools/glmcp.py type 'RUN\r'
```

Click the Gearlynx window to play: arrow keys, Z is A, X is B, A is Option 1.
For the settings needed once, renamed cartridges and errors see
[testing.md](../docs/testing.md#gearlynx-on-the-pc-project-in-the-dev-container).

Both games use driver variables at the addresses 176 to 194 (`build/basic.sym`):
a build with other drivers or new variables may move them.

## DEAD CENTER

You are surrounded and cannot move. Zombies shamble in from every edge of the
screen; one touch costs a life, and you have three.

| Button | |
| --- | --- |
| D-pad | shoot in that direction, 8 ways; hold it to keep shooting |
| A | start |
| B | quit to BASIC (on the title screen) |
| Option 1 | pause; the on-screen keyboard's BREAK key stops the program |

Every wave is bigger and faster. Zombies score 10. From wave 3 some of them
run (orange, 20 points), from wave 5 some wear armor (gray, two hits, 30
points).

### How it works

The rules are BASIC: waves, aiming, scores, sounds and the title. The sprites
are moved by a 733 byte engine in machine code,
[deadcenter.src](deadcenter.src), that runs in the vertical blank interrupt.
So the picture keeps 30 frames per second while BASIC goes round its main loop
about 34 times per second.

| Lynx | Used for |
| --- | --- |
| Suzy sprites | everything but the text |
| Hardware scaling | logo, splatter, the lantern light, the last zombie |
| Hardware collision detection | shots and bites, exact to the pixel |
| Flipped sprites | the light is one quarter, drawn 4 times |
| Double buffering | no flicker |
| Palette | lantern color per wave, its flicker, the red flash |
| Mikey audio, 4 channels | shots, splatter, groans, heartbeat, title tune |
| Stereo, on a Lynx that has it | groans come from the zombie's side |

BASIC and the engine share objects of 32 bytes, described at the top of
`deadcenter.src`. BASIC starts one by copying a template:
`POKE CT,template:POKE CS,object:U=USR(0)`. When a shot hits, the engine
leaves the number of the zombie for BASIC to `PEEK`.

### Change it

Edit `deadcenter.bas` (the pictures are text, from line 3100) and make a new
tape. The program needs `-c`, which leaves out comments and spaces: only about
370 bytes are free while it runs. Compaction preserves spaces within DATA
values and rejects jumps to removed REM lines.

```bash
python3 tools/mktap.py -c games/deadcenter.bas
```

After a change of the engine, assemble it and put it into the listing first:

```bash
(cd games && asm deadcenter.src +O/build/deadcenter.bin)
python3 tools/mldata.py games/deadcenter.bas build/deadcenter.bin
```

The program must not wait in one place for more than a second, for example in
`INPUT`: the engine then takes it for stopped and gives the screen back to
BASIC.

## METEOR RUN

Fly through a meteor storm. Dodging a meteor scores 1, shooting one scores
10; every 8 hits the storm gets faster. You have three ships.

| Button | |
| --- | --- |
| D-pad | fly (the green sight shows where a shot goes) |
| A | start, fire |
| B | quit to BASIC (on the title screen) |
| Option 1 | pause; the on-screen keyboard's BREAK key stops the program |

### Change it

`LIST` and edit it on the Lynx and `SAVE` it with `lynxtape.py save`, or edit
`meteor.bas` and make a new tape:

```bash
python3 tools/mktap.py games/meteor.bas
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
control blocks live from there to the display buffer.
