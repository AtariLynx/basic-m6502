# Testing

## Python regression tests

Run `python3 -m unittest discover -s tools -p 'test_*.py' -v` to check the
translator's LOAD/SAVE switch, tape generation and boot-screen sprite packing.
The keyboard colour rendering test also needs `py65` and HandyAsm; it is
skipped when either is unavailable.

## Driver feature matrix

Run `bash tools/test-driver.sh` to assemble all combinations of serial,
LCD and keyboard, verify feature-specific symbols and reject
keyboard without LCD. This checks assembly, not device behavior; runtime
behavior requires emulator or hardware testing.

## Boot screen

The boot screen was booted in Gearlynx 1.2.40 through the real boot ROM, with the
display memory filled with `$F7` at power-on (the boot ROM clears it): every
pixel of the frame buffer (`$0400`) matches the sprites in `src/boot/boottitle.src`,
on the black (pen 10) of `ClearSprite` in `src/title.src`,
and BASIC starts afterwards.

## 1. The translated BASIC alone (py65)

`tools/sim/sim.src` wraps `src/m6502.src` with memory mapped host I/O;
`tools/simbasic.py` runs it on py65's 65C02 core. No Lynx hardware is
involved, so this isolates translation problems.

```bash
pip install py65
printf '45000\n\n\nPRINT 2+2\n10 PRINT "HI":GOTO 10\nRUN\n\003\n' > t.txt
tools/sim/build-sim.sh -i t.txt              # translate, assemble sim.src, run
tools/sim/build-sim.sh --interactive         # type at it (end with EOF)
```

The first three lines answer `MEMORY SIZE?`, `TERMINAL WIDTH?` (in the
simulator nothing pre-answers them). Note that the harness delivers all
input instantly, so a `^C` line is seen by `ISCNTC` before `RUN` executes
its first statement.

## 2. Gearlynx, headless, over MCP

Gearlynx needs the Lynx boot ROM (512 bytes, md5
`fcd403db69f54290b51035d82f835e7b`). Put it in the repository root as
`LYNXBOOT.IMG` (git-ignored) or pass its path.

The quickest way to interact is the terminal mode:

```bash
gearlynx --headless --mcp-http --portable &        # MCP server on http://127.0.0.1:7777/mcp
python3 tools/glmcp.py terminal build/basic.lnx
```

It boots the ROM and then behaves like a serial terminal: lines you type go
to BASIC, BASIC's output appears as it is printed, Ctrl-C sends a BREAK,
`/screen lcd.png` saves the LCD, `/quit` exits. (Output appears per line,
so an `INPUT` prompt without a newline shows up only after you answer.)

Step by step, the same thing with individual commands:

```bash
python3 tools/glmcp.py boot build/basic.lnx   # load_bios, load_media, enable debug output, run
sleep 10                                           # boot block hash + sign-on
python3 tools/glmcp.py log                    # everything BASIC printed
python3 tools/glmcp.py type '10 FOR I=1 TO 5\r20 PRINT I,I*I\r30 NEXT\rRUN\r'
python3 tools/glmcp.py log
python3 tools/glmcp.py screen lcd.png         # LCD console screenshot
python3 tools/glmcp.py type '\x03'            # control-C (python escapes are not interpreted; use a script)
python3 tools/glmcp.py call get_uart_status
python3 tools/glmcp.py call read_memory '{"area":0,"offset":"00B0","size":16}'
```

### LOAD and SAVE in the emulator

```bash
python3 tools/glmcp.py type '10 PRINT "HI"\r'
python3 tools/glmcp.py save hi.tap       # types SAVE, takes the tape from the UART trace
python3 tools/glmcp.py type 'NEW\r'
python3 tools/glmcp.py load hi.tap       # types LOAD, plays the tape as serial input
```

`save` turns on the `mikey.uart.transfers` trace while BASIC sends and
collects the `TX START` bytes. `load` fills the driver's serial receive buffer
(fast, any byte values); the UART itself can be exercised by writing each byte to `SERDAT`
(`$FD8D`) with `write_mikey_register`, which the emulated wire loops back to
the receiver. That is slow (one MCP call per byte) and not a timing test: if
two writes land within one character time the second overwrites the first
in the transmitter, so a rare checksum error there says nothing about the
driver. Tapes from the emulator and from hardware are the same files.

`glmcp.py type` writes into the driver's serial receive ring buffer (`$0300`)
and waits for BASIC to make room when it is full. This needs a build with the
serial driver, and its `basic.sym` next to the ROM for the addresses of
`RxHead` and `RxTail`. The emulator must be running (not paused). For scripted sessions import `glmcp` from
Python (see the test snippets in the git history) or use `glmcp.py session
rom inputfile`.

What was verified this way (Gearlynx 1.2.40):

- `.lnx` boots through the real boot ROM and the Epyx boot block
- banner, auto-answered start-up dialogue, `43774 BYTES FREE`
- `PRINT`, floating point, strings, `FOR/NEXT`, program entry, `RUN`, `LIST`,
  `PEEK`, `GET`, lower case input converted to upper case
- control-C → `BREAK IN 20`, `PRINT I`, `CONT`
- serial receive path: characters written to `SERDAT` by the debugger are
  looped back on the wire, received by the IRQ handler, buffered and
  consumed by BASIC
- transmit path: `get_uart_status` shows 9615 baud, `TXOPEN`, `PAREVEN`,
  last transmitted byte, no errors
- `SAVE`, `NEW`, `LOAD`, `LIST`, `RUN` round trip, both through the
  receive buffer (`glmcp.py save/load`) and through the UART receive interrupt (each tape
  byte written to `SERDAT` with `write_mikey_register`, looped back by the
  emulated wire); a 2121 byte tape (40 lines) arrived byte for byte, with
  no UART errors and `RxOvf` 0. In one of six such runs the checksum
  failed (`ERR`); `RxOvf` was 0, so the ring buffer did not overflow. Not
  explained; the suspect is the injection through the debugger (see below)
- LOAD aborted by BREAK (`KbdBreak` set) and by a corrupted tape: `BREAK`
  or `ERR`, program cleared, BASIC continues
- receive speed of `CQCSIN`: 966 16 MHz ticks per byte on average (≈60 µs,
  from the `cpu.instructions` trace), against 1144 µs per character at 9615
  baud

### Gearlynx on the PC, project in the Dev Container

Run the Gearlynx window on the PC, to see and play, and send programs to it
from the dev container. This is for Docker Desktop, tested on Windows; for
other setups see [below](#other-networks).

**1. On the PC, once.** Download
[Gearlynx](https://github.com/drhelius/Gearlynx/releases) and start it.

- **Emulator > BIOS > Load BIOS...**: choose the Lynx boot ROM,
  `LYNXBOOT.IMG`.
- **Emulator > Pause When Inactive**: switch it off. Older versions (seen in
  1.2.34, not in 1.2.40) otherwise stop as soon as another window is active,
  in the middle of a transfer too.

**2. On the PC, start BASIC** with the MCP server, in the project directory:

```powershell
C:\Gearlynx\Gearlynx.exe --mcp-http build\basic.lnx
```

`basic.sym` must be next to `basic.lnx` and have the same name: the loader
finds BASIC's input buffer with it. For a renamed cartridge copy the symbols of
the same build along (`copy build\basic.sym build\basic-1.0.sym`), or give them
as second argument: `... build\basic-1.0.lnx build\basic.sym`.

**3. In the dev container, connect:**

```bash
export GEARLYNX_MCP=http://host.docker.internal:7777/mcp
export GEARLYNX_MCP_HOST=127.0.0.1:7777
python3 tools/glmcp.py call debug_continue
```

Docker Desktop passes the connection on to the PC's own `127.0.0.1`, so no
published port, token or firewall rule is needed. The second line is: Gearlynx
only accepts the address it listens on as HTTP `Host`. `debug_continue` starts
the emulation, which waits at power-on when the MCP server is on (**F5** in the
Gearlynx window does the same).

**4. Send a game** when BASIC shows `OK`, after about 10 seconds:

```bash
python3 tools/glmcp.py load games/deadcenter.tap     # or games/meteor.tap
python3 tools/glmcp.py type 'RUN\r'
```

`load` types `LOAD` itself. The title screen appears about 8 seconds after
`RUN`. To send another game, press B on the title screen first: that quits to
`OK`.

**5. Play** in the Gearlynx window (click it first):

| Lynx | Default key |
| --- | --- |
| D-pad | arrow keys |
| A, B | Z, X |
| Option 1 (on-screen keyboard, pause) | A |

The PC's keyboard does not type into BASIC. Use the on-screen keyboard, or
`python3 tools/glmcp.py terminal` in the container (`/quit` ends it). Switch
**Debug > Enable** off to hide the debugger windows.

If it does not work:

| Message | Cause |
| --- | --- |
| `cannot reach ...` | Gearlynx is not running, or without `--mcp-http`, or on another port: the **Debug > MCP Server** menu shows it. Change both variables. |
| `HTTP 403` | `GEARLYNX_MCP_HOST` is not set, or has another port than Gearlynx |
| `symbol RxHead not found` | no symbols, see step 2. Or load them now, with the path on the PC: `python3 tools/glmcp.py call load_symbols '{"file_path":"E:\\basic-m6502\\build\\basic.sym"}'` |
| `serial input not consumed` | BASIC is not at `OK`, or the emulator is paused. After `call debug_continue`, `load` again: if the first transfer stopped half way this one ends it with `ERR`, and the next one works. |

File names in `boot`, `load_media` and `load_symbols` are opened by Gearlynx,
so on the PC. `glmcp.py boot` therefore does not work from the container;
the files for `load` and `save` are the container's.

#### Without the container

`glmcp.py` needs only Python, so everything also works on the PC itself, with
no variables to set:

```powershell
C:\Gearlynx\Gearlynx.exe --mcp-http
py tools\glmcp.py boot build\basic.lnx              # also loads LYNXBOOT.IMG
py tools\glmcp.py load games\deadcenter.tap         # at BASIC's OK
py tools\glmcp.py type 'RUN\r'
```

#### Other networks

Without Docker Desktop, for example with plain Docker on Linux or a Gearlynx on
another machine, the container cannot reach the `127.0.0.1` of Gearlynx. Let it
listen on the machine's LAN address (here `192.168.1.20`); it then requires a
token:

```bash
export GEARLYNX_MCP_HTTP_TOKEN=choose-a-secret
gearlynx --mcp-http --mcp-http-address 192.168.1.20 build/basic.lnx
```

In the dev container:

```bash
export GEARLYNX_MCP=http://192.168.1.20:7777/mcp
export GEARLYNX_MCP_TOKEN=choose-a-secret
```

Allow port 7777 in the machine's firewall. The token travels in clear text: use
this on trusted networks only. `HTTP 401` means that the token is wrong.

GitHub Codespaces run in the cloud and cannot reach your machine; use the
headless Gearlynx inside the container there (section above).

### Interactive debugging

Start Gearlynx with a GUI (`gearlynx build/basic.lnx`) — the symbol file
`build/basic.sym` is picked up automatically, so the disassembler shows
`OUTCH`, `SerPut`, `NEWSTT`, `FRMEVL`, … The Trace Logger window with
*Debug Output* enabled shows BASIC's output; the UART window shows the
serial traffic.

Speed: this BASIC executes roughly 650 statements per second on the Lynx
(`10 I=I+1:20 IF I<30000 THEN 10` ≈ 320 iterations/s), about twice a
Commodore 64. Output is limited by the serial line (≈ 870 characters/s).

## 3. Real hardware

BASIC and its serial transfers have also been tested on real Lynx hardware.

- ComLynx connector: data on one pin, open collector with pull-up to +5 V,
  plus ground and +5 V. Use a ComLynx-to-TTL-serial adapter (the TTL `TX`
  must be open collector / diode-isolated onto the data line, `RX` reads the
  line) and a 5 V tolerant USB serial adapter.
- Terminal: **9600 baud, 8 data bits, mark parity, 1 stop bit** (8M1), no flow
  control. Local echo *off*: the adapter wires the terminal's TX and RX onto
  the same line, so the terminal already receives what it sends, and the
  Lynx therefore does not echo serial input back (it would appear twice).
  Send line ends as CR.
  Backspace or DEL deletes a character; `@` deletes the line (BASIC's
  convention).
- Program entry: paste text line by line with a small delay (≥ 50 ms per
  line) — BASIC tokenises each line before it can accept the next, and the
  256 byte receive buffer covers short bursts only.
- Everything typed while BASIC is *printing* will collide with the output
  on the single wire.
- LOAD/SAVE: close the terminal program (the port can only be opened once)
  and use the tape recorder at BASIC's `OK` prompt:

  ```bash
  pip install pyserial
  python3 tools/lynxtape.py -p /dev/ttyUSB0 save hello.tap
  python3 tools/lynxtape.py -p /dev/ttyUSB0 load hello.tap
  ```

  It types `SAVE`/`LOAD` itself, waits for BASIC's CR LF before sending (the
  wire is half duplex), and checks both checksums.

### The serial port from the dev container (Windows host)

A container cannot open `COM7`. Either run the tool on Windows, where the
port is (Python and pyserial are all it needs):

```powershell
py -m pip install pyserial
py tools\lynxtape.py -p COM7 load games\meteor.tap
```

or hand the USB adapter to the WSL 2 kernel, which Docker Desktop's
containers share, with [usbipd-win](https://github.com/dorssel/usbipd-win):

```powershell
usbipd list                          # find the BUSID of the COM port
usbipd bind --busid <BUSID>          # once, in an administrator shell
usbipd attach --wsl --busid <BUSID>  # after every plug-in or restart
usbipd detach --busid <BUSID>        # give the COM port back to Windows
```

While attached, the COM port does not exist on Windows. In the container it
is `/dev/ttyUSB0` (or `/dev/ttyACM0`). `devcontainer.json` allows these
devices and creates `ttyUSB0`-`3` and `ttyACM0`-`3` at start, so the names
exist even with nothing attached: opening one then fails with "No such
device". The WSL kernel has drivers for FTDI, CP210x, CH340/CH341 and CDC
ACM adapters, but not for the Prolific PL2303; use the Windows way for that.

The LCD shows the same text as the terminal; if the terminal shows nothing
but the LCD does, check the cable and baud rate. If nothing shows at all,
the boot block check failed (title screen stays) or the cartridge is not
recognised.
