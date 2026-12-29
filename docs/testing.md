# Testing

## Driver feature matrix

Run `bash tools/lynx/test-driver.sh` to assemble all combinations of serial,
LCD and keyboard, verify feature-specific symbols and reject
keyboard without LCD. This checks assembly, not device behavior. The
emulator and hardware tests below are still needed for runtime behavior.

## Boot screen

The boot screen was booted in Gearlynx 1.2.40 through the real boot ROM, with the
display memory filled with `$F7` at power-on (the boot ROM clears it): every
pixel of the frame buffer (`$0400`) matches the sprites in `src/sprites/boottitle.src`,
on the black (pen 10) of `ClearSprite` in `src/title.src`,
and BASIC starts afterwards. Not yet tried on hardware.

## 1. The translated BASIC alone (py65)

`tools/lynx/sim/sim.src` wraps `src/m6502.src` with memory mapped host I/O;
`tools/lynx/simbasic.py` runs it on py65's 65C02 core. No Lynx hardware is
involved, so this isolates translation problems.

```bash
pip install py65
printf '45000\n\n\nPRINT 2+2\n10 PRINT "HI":GOTO 10\nRUN\n\003\n' > t.txt
tools/lynx/sim/build-sim.sh -i t.txt              # translate, assemble sim.src, run
tools/lynx/sim/build-sim.sh --interactive         # type at it (end with EOF)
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
python3 tools/lynx/glmcp.py terminal build/basic.lnx
```

It boots the ROM and then behaves like a serial terminal: lines you type go
to BASIC, BASIC's output appears as it is printed, Ctrl-C sends a BREAK,
`/screen lcd.png` saves the LCD, `/quit` exits. (Output appears per line,
so an `INPUT` prompt without a newline shows up only after you answer.)

Step by step, the same thing with individual commands:

```bash
python3 tools/lynx/glmcp.py boot build/basic.lnx   # load_bios, load_media, enable debug output, run
sleep 10                                           # boot block hash + sign-on
python3 tools/lynx/glmcp.py log                    # everything BASIC printed
python3 tools/lynx/glmcp.py type '10 FOR I=1 TO 5\r20 PRINT I,I*I\r30 NEXT\rRUN\r'
python3 tools/lynx/glmcp.py log
python3 tools/lynx/glmcp.py screen lcd.png         # LCD console screenshot
python3 tools/lynx/glmcp.py type '\x03'            # control-C (python escapes are not interpreted; use a script)
python3 tools/lynx/glmcp.py call get_uart_status
python3 tools/lynx/glmcp.py call read_memory '{"area":0,"offset":"00B0","size":16}'
```

### LOAD and SAVE in the emulator

```bash
python3 tools/lynx/glmcp.py type '10 PRINT "HI"\r'
python3 tools/lynx/glmcp.py save hi.tap       # types SAVE, takes the tape from the UART trace
python3 tools/lynx/glmcp.py type 'NEW\r'
python3 tools/lynx/glmcp.py load hi.tap       # types LOAD, plays the tape as serial input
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

### Gearlynx on your host machine, client in the dev container

You can run the Gearlynx GUI on the host (to watch the LCD and use the
debugger windows) and drive it from the container. Two rules of the
Gearlynx HTTP transport matter:

- a non-loopback bind address requires a bearer token in the environment
  variable `GEARLYNX_MCP_HTTP_TOKEN` (the server refuses to start without it);
- the HTTP `Host` header must be the numeric `ip:port` the connection
  arrives on. Host names such as `host.docker.internal` are rejected (403),
  so use the host's IP address in the URL.

On the host (replace `192.168.1.20` with the host's LAN IP, found with
`ipconfig` / `ip addr` / `ifconfig`):

```bash
# Windows PowerShell:  $env:GEARLYNX_MCP_HTTP_TOKEN="choose-a-secret"
export GEARLYNX_MCP_HTTP_TOKEN=choose-a-secret
gearlynx --mcp-http --mcp-http-address 192.168.1.20 path\to\build\basic.lnx
```

Allow the firewall prompt for port 7777 (Windows asks on first start; on
Linux open the port with `ufw allow 7777/tcp` or similar). Load the boot
ROM through the GUI once; the ROM path on the command line is a *host*
path — `glmcp.py boot` cannot load container files into a host emulator.

In the dev container:

```bash
export GEARLYNX_MCP=http://192.168.1.20:7777/mcp
export GEARLYNX_MCP_TOKEN=choose-a-secret
python3 tools/lynx/glmcp.py call debug_get_status   # connectivity check
python3 tools/lynx/glmcp.py terminal                # no ROM argument: it is already loaded
```

Error messages from `glmcp.py` tell you which of the two rules was
violated (401 → token, 403 → Host header; `GEARLYNX_MCP_HOST=ip:port`
overrides the header if you must connect through a different address).

Notes:

- Docker Desktop (Windows/macOS) containers reach the host's LAN IP
  directly; plain Docker on Linux does too (containers are NATed onto the
  host network). `host.docker.internal` would also route to the host but
  fails the Host header check unless you set `GEARLYNX_MCP_HOST` to the
  IP Gearlynx actually sees — binding to the LAN IP avoids guessing.
- GitHub Codespaces run in the cloud and cannot reach your machine; use
  the headless Gearlynx inside the container there (section above).
- The token travels in clear text on your LAN; use this on trusted
  networks only and stop Gearlynx when done.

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
  python3 tools/lynx/lynxtape.py -p /dev/ttyUSB0 save hello.tap
  python3 tools/lynx/lynxtape.py -p /dev/ttyUSB0 load hello.tap
  ```

  It types `SAVE`/`LOAD` itself, waits for BASIC's CR LF before sending (the
  wire is half duplex), and checks both checksums. Not yet tried on
  hardware.

### The serial port from the dev container (Windows host)

A container cannot open `COM7`. Either run the tool on Windows, where the
port is (Python and pyserial are all it needs):

```powershell
py -m pip install pyserial
py tools\lynx\lynxtape.py -p COM7 load games\meteor.tap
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
