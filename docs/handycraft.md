# HandyCraft

HandyCraft (`/opt/epyx/HANDY/handycraft`, version 1.59 of 12 May 1989, by RJ
Mical) is the Epyx sprite tool. It has two jobs:

1. **Convert artwork**: read an IFF picture drawn on the Amiga and write Lynx
   source code: packed image data plus a sprite control block (SCB).
2. **Emulate the display**: show the sprites of a Lynx program on the Amiga
   screen. This was for developers without Lynx hardware: their code ran on
   an Apple IIe, which also has a 65C02, and HandyCraft was its display.

It is an Amiga GUI program and never talks to the target machine itself;
Handebug does.

Where the information comes from is marked where it matters:

- *tested*: done with this executable in FS-UAE
- *Epyx*: the [user's guide](https://github.com/AtariLynx/handy-docs/blob/main/docs/handy-software-programmers-guide/handycraft-users-guide.md)
  and [release notes](https://github.com/AtariLynx/handy-docs/tree/main/docs/release-notes)
  0.4 to 0.8.2, some of which describe older versions
- *code*: read from the disassembled executable, not tried

## Quick start

1. Make `HANDY:` point to the directory with `handycraft` and
   `handycraft.config`, and edit the three `HOME…` paths in the config.
2. In the CLI: `stack 8000`, then `HANDY:handycraft`.
3. Press `p`, type the name of an IFF file, press Return.
4. Set the sprite's properties in the editor and leave it with `OK!`.
5. Press `w`, check the file name, click `OK!`. The result is `<name>.src`.

HandyCraft opens a nearly empty screen without menus. All commands are single
keys; `HELP`, `/` or `?` lists them.

## Running it

**vamos cannot run it.** It has no Amiga screen, so HandyCraft stops with
`Out of memory.  HECK!`. Use a real Amiga or an emulator.

| Requirement | Details |
| --- | --- |
| Assign | `Assign HANDY: <directory>`; the program reads `HANDY:handycraft.config` at the start |
| Stack | `stack 8000` in the same CLI, right before starting it; at least 6000 (*Epyx*). Too small a stack caused many of its crashes |
| Memory | As much CHIP RAM as possible. Tested with 1 MB and with 2 MB CHIP + 4 MB FAST |
| Kickstart | A real Kickstart 1.2/1.3 ROM is the environment it was written for (not tested here) |

### FS-UAE

This starts it without a Kickstart ROM, using the free AROS ROM built into
FS-UAE (*tested*, version 3.2.35):

```bash
mkdir -p hd/S hd/art hd/out
cp /opt/epyx/HANDY/handycraft /opt/epyx/HANDY/handycraft.config hd/
printf 'handycraft\n' > hd/S/Startup-Sequence
# edit hd/handycraft.config: HOMEPASTE HANDY:art, HOMEWRITE HANDY:out, HOMEWORLD HANDY:art
fs-uae --amiga-model=A500+ --uae_cpu_speed=max \
       --chip-memory=2048 --fast-memory=4096 --kickstart-file=internal \
       --hard-drive-0=hd --hard-drive-0-label=HANDY
```

The volume label `HANDY` replaces the assign. With AROS:

- these work: start-up, config, file requesters, reading IFF files, writing
  source, emulation mode
- the **sprite editor stays an empty grey screen**, also with a larger stack
- the list of file names in the requesters stays empty; click the name field
  and type the name

As `p` always opens the editor, AROS is only good for a first look. For real
work use a Kickstart ROM: `--kickstart-file=/path/to/kick13.rom`.

## Configuration

`HANDY:handycraft.config` is a text file; `;` starts a comment. The `s`
command loads and saves settings. The copy in the SDK still has the
paths of the game *Klax*.

| Setting | Meaning |
| --- | --- |
| `HOMEPASTE path` | where `p` looks for artwork |
| `HOMEWRITE path` | where sprite source is written |
| `HOMEWORLD path` | directory for `i` and `o` (all sprites of the editor at once) |
| `COLORS rgb …` | the 16 colours of the screen, 3 hex digits each |
| `DISKNAME DEVICE` or `VOLUME` | show disks as `DF0:` or by their volume name |
| `PIXELPRESET1` … `3` | 16 numbers: data pixel value for Amiga colours 0–15, see [Colours](#colours) |
| `CHIPMEM n` | bytes of CHIP RAM for the sprite memory manager |
| `DATASUFFIX text` | added to the sprite name to form the label of the image data, up to 12 characters |

## Converting artwork

### The picture

- An IFF ILBM file: a picture or a brush of Deluxe Paint, at most 16 colours.
  Compressed files are fine (*tested*).
- Save each sprite as a brush of its own; HandyCraft converts the whole file.
- **Name the file like the label you want, without an extension.** The file
  name becomes the sprite name: `ball` gives the labels `ball` and `ballData`,
  whereas `ball.iff` gives `ball.iff`, which is not a valid label. The names
  can also be changed in the editor.

### The editor

`p` opens it for a new sprite, `e` for the selected one. Click a sprite to
select it. The choices (names from the program; explanations from *Epyx*):

| Gadget | Purpose |
| --- | --- |
| `Sprite Name`, `Data Name`, `Data Name Suffix`, `Next Sprite` | labels in the source; `Next Sprite` is the link to the next SCB, empty = `$0000` |
| `Edit Sprite Type` | normal, background, non-colliding, shadow, … |
| `Edit Image Border` | add or trim a line at the left, top, right or bottom |
| `Edit Sprite Center` | reference point that is placed at the sprite's position |
| `Edit Color Tables` | see [Colours](#colours); `Grab Sprite` is here too |
| `Edit Particulars` | flips, `Compacted Data`/`Literal Data`, trimming, first drawing direction, which SCB fields to reload, palette reload, bits per pixel |
| `Edit Scale Sample`, `Edit Scale-3 Table` | preview of scaling; the first also has the [position](#position-and-order) and velocity. Do not use Scale-3: it sets `ALGO_3`, which `harddefs.i` marks as broken in the hardware |
| `Use Palette` | make the sprite's palette the palette of the screen |

*Trim edges* removes pixels of Lynx pen 0 around the image. Bits per pixel can
be set higher than needed, but not lower.

For very small sprites try both compacted and literal data; `I` shows the size.

### Colours

Each colour of the picture passes two tables (`Edit Color Tables`):

```
Amiga colour ──► data pixel (value stored in the image) ──► Handy colour (Lynx pen, via the SCB palette)
```

The `Data Pixel` column decides the bits per pixel:

| Gadget | Result |
| --- | --- |
| `Packed` | numbers the used colours 0, 1, 2, …: the fewest bits per pixel. The default |
| `1 TO 1` | data pixel = Amiga colour number |
| `Pre 1`–`Pre 3` | one of the presets from the config |
| `Edit 1`–`Edit 3` | edit a preset |

The choice is also used for the next sprites you paste.

### Position and order

All of this section is *code*.

**Position.** Drag a sprite with the left mouse button. There is no live display
of the coordinates; to see them:

- `e`, then `Edit Scale Sample`: the `POSITION` fields `X :` and `Y :` show the
  position and accept exact values. Leave with `OK!`; `CANCEL` restores the old
  values.
- `w`: the same numbers are written as `HPos` and `VPos`.

The position is that of the reference point (`Edit Sprite Center`), not of the
top left corner. A new sprite starts at 80, 51, the middle of the 160×102
window. If a sprite moves by itself, set its `VELOCITY` fields in the same
window to 0, or freeze everything with `z`.

**Order.** A new sprite is in front of the others. `B` puts the selected sprite
behind all others; there is no key for the opposite. To set a complete order,
select each sprite and press `B`, starting with the front one and ending with
the one at the back.

On the Lynx the order is that of the SCB chain: the first SCB is drawn first
and so is at the back. HandyCraft's order does not set `Next Sprite`; fill it in
yourself or link the SCBs in your program.

### Writing source

| Key | Output |
| --- | --- |
| `w` | image data and SCB of the selected sprite, `<name>.src` |
| `W` | the same for all sprites, a file each |
| `G` | the same for all sprites, in one file |
| `O` | image data only |
| `P` | the palette of the screen: 16 green bytes, then 16 blue/red bytes |
| `I` | shows the size of the image data |

A result (*tested*; the bytes are shortened):

```
ballData
; Handy Sprite Image Data
; Bits per Pixel = 3
; Next data is down-right
	.BYTE	$04,$20,$2b,$00
	...
	.BYTE	$00
; 84 total image bytes
ball
; Handy Sprite
	.BYTE	THREE_PER_PIXEL+NORMAL_SPRITE ; Control 0
	.BYTE	RELOAD_HVST ; Control 1
	.BYTE	$00 ; Control 2
	.WORD	$0000	; Next Sprite
	.WORD	ballData	; ImageData
	.WORD	80	; HPos
	.WORD	51	; VPos
	.WORD	$0000	; HSize
	.WORD	$0000	; VSize
	.WORD	$0000	; Stretch
	.WORD	$0000	; Tilt
	; Palette
	.BYTE	$03,$7c,$e0,$00
```

- It assembles with HandyAsm after `.IN 6502:include/harddefs.i`.
- **Check `HSize` and `VSize`: `$0100` is 1:1.** They are zero here because
  the editor was bypassed for this test (it does not work under AROS); a
  sprite of size 0 is invisible.
- The palette has only as many bytes as the depth needs (2 bytes for 2 bits
  per pixel, 4 for 3 bits).
- Writing can take a minute on an emulated A500; the mouse pointer changes
  while it works.
- `JAMES COMPRESSION` on the screen names the packing method, after its author
  James Donald. It finds the smallest packing: for the chip of the boot screen
  it needs 760 bytes, the same as our own `mktitle.py`.

## Display emulation

`h` switches between the editor display and `HANDY EMULATION MODE`:

```
Lynx program and monitor on an Apple IIe ──parallel port──► Handebug ──Amiga message──► HandyCraft
```

The program does not send pixels. For each sprite it sends the SCB and the **name
of the Amiga artwork file**; HandyCraft loads the file and draws it in a
160×102 window. So the art must be reachable from the Amiga under that name.

To use it: start Handebug and HandyCraft, press `h`, then start the program
from Handebug. Without HandyCraft, Handebug reports `HandyCraft not running!`.

The program must be built with the early SDK, whose `SPRITES` and `DISPLAY`
macros sent the data when `HANDYIO` was not defined. SDK release 1.1 removed
this Apple IIe support (*Epyx*), so nothing built with the SDK that survives
shows up in HandyCraft. The messages themselves still work and are described
next.

### Messages

*Tested* with a small Amiga program in place of Handebug, unless marked.

Send Exec messages to the public port `HAHInputPort`. The word at offset 20 of
the message is 1 and the long word at 22 points to a buffer: one length byte,
then that many bytes. Reuse the message only after HandyCraft replied.

| First byte | Meaning | Following buffers |
| --- | --- | --- |
| 1 | sprites of this frame | one per sprite, then one with two zero bytes |
| 2 | show the frame | – |
| 3 | palette | 32 bytes: green 0–15, blue/red 0–15, as in the hardware registers |
| 4, 5 | one 16 bit value each, presumably `HOFF` and `VOFF` (*code*) | – |

A sprite buffer (words are low byte first):

| Bytes | Content |
| --- | --- |
| 2 | address of the SCB, not 0 |
| 3 | sprite control 0, sprite control 1, collision |
| 4 | next sprite, image data (ignored) |
| 12 | hpos, vpos, hsize, vsize, stretch, tilt. Always all six; `RELOAD_…` tells which are used |
| 8 | SCB palette |
| 1 + n | length and file name of the art, for example `HANDY:art/ball`, with a zero byte at the end (counted) |
| 2 | x and y of the reference point in the image |
| 16 | data pixel value for each of the 16 Amiga colours |

Sprites with `SKIP_SPRITE` set are ignored. Stretch and tilt are accepted, but
the release notes never say that they are drawn.

## Controlling Handebug

HandyCraft passes these keys on to a running Handebug (port
`HandebugCommands`, codes in the devkit's `handebug/handycmds.h`):

| Key | Handebug | Key | Handebug |
| --- | --- | --- | --- |
| F1 | go | F6 | upload |
| F2 | continue | F9 | bootstrap |
| F3 | single step | F10 | stop the program (NMI) |
| F4 | step over a `JSR` | Shift-F1 | hide or show Handebug |
| F5 | download | Ctrl-C, Ctrl-D, Ctrl-S | show code, data, symbols |
| | | Ctrl-Q | quit Handebug |

F7, F8, the other shifted keys and Ctrl-T are sent too, but Handebug 1.50
ignores them when they come from HandyCraft (*code*).

## Seeing a sprite on a real Lynx

1. Write the source with `w` and include it in your program.
2. Assemble with HandyAsm.
3. Download the `.bin` with Handebug (F5) and start it (F1). `Howdebug` is the
   version for the Howard board (not in `epyx-sdk`), `Mandebug` the one for
   Mandy/Pinky (*Epyx*, release 1.1).

## All commands

| Key | Command | Key | Command |
| --- | --- | --- | --- |
| `a` | available memory | `A` | average frames per second |
| `b` | screen to the back | `B` | selected sprite behind the others |
| `c` | change colours | `C` | CHIP RAM for the memory manager |
| | | `D` | debug the memory manager |
| `e` | edit the selected sprite | `E` | same as `e` |
| `f` | free emulator memory | `F` | free editor memory |
| | | `G` | write all sprites to one file |
| `h` | emulation mode on/off | | |
| `i` | load all sprites (saved with `o`) | `I` | size of the image data |
| `k` | remove the selected sprite | | |
| `o` | save all sprites with their settings | `O` | write image data only |
| `p` | paste an IFF file as new sprite | `P` | write the palette |
| `q` | quit | `Q` | same as `q` |
| `r` | reset the display | `R` | delete a file |
| `s` | load or save settings | `S` | show the current scale |
| `t` | title bar on/off | `T` | same as `t` |
| `v` | close the Workbench | `V` | open the Workbench |
| `w` | write the selected sprite | `W` | write all sprites, a file each |
| `x` | double size on/off | | |
| `z` | freeze on/off | `Z` | automatic zoom of the selected sprite on/off; not its order (*code*) |
| `/` `?` `HELP` | list of commands | Space | screen to the front/back (*code*) |
| `+` `-` | longer/shorter frame delay (*code*) | | |

Left mouse button: select a sprite, or drag it (*code*). Right button and moving
sideways: scale it. `d`, `1`, `3`, `4` and `7` do something too, but are not documented; `d`
switched the compression method until version 1.51 dropped the choice.

RightAmiga-X clears a text field in a requester.

## Problems

| Symptom | Cause and remedy |
| --- | --- |
| `Out of memory.  HECK!` at the start | run under vamos; see [Running it](#running-it) |
| `CHIP Memory Manager OUT OF MEMORY!` | raise `CHIPMEM` or use `C` |
| Out of memory while working | `f`, `F`, `v`; close other programs or reboot, because it needs large unfragmented blocks |
| Random crashes | `stack 8000` |
| Requester opens in a missing directory | the config still has the `MegaFileHD:klax` paths |
| Editor is an empty grey screen | AROS ROM; use a Kickstart ROM |
| Assembler rejects the label | a dot in the file name, see [The picture](#the-picture) |

## Without HandyCraft

`tools/mktitle.py` contains a packer for Suzy's sprite format
(`write_packed`) and an IFF writer (`write_iff`). It drew the
[original boot screen](cartridge.md#artwork-for-deluxe-paint) and needs no Amiga.
