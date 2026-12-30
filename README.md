# Microsoft BASIC for the Atari Lynx

A port of Microsoft BASIC M6502 Version 1.1 to the Atari Lynx. It runs from a
cartridge image, displays a text console on the Lynx LCD, and provides an
on-screen keyboard and a ComLynx serial terminal interface.

The port translates the original, unmodified [Microsoft source](m6502.asm)
from MACRO-10 to HandyAsm and adds a Lynx-specific driver. The full toolchain uses 
the original [Epyx Handy Software Development Kit](https://github.com/AtariLynx/handy-devkit).

See the [historical overview](docs/microsoft-basic-history.md) for the original
interpreter's background.

## Features

- BASIC with floating-point arithmetic, strings, arrays and approximately
  44 KB free for programs.
- A 40-by-17-character LCD console and an on-screen keyboard: press Option 1
  to show or hide it, use the D-pad to select keys, A to type and B to delete.
- A serial terminal over ComLynx at 9600 baud, 8 data bits, mark parity and
  1 stop bit (8M1).
- `SAVE` and `LOAD` over serial, with a Python tape recorder on the host.
- Two example games: [DEAD CENTER and METEOR RUN](games/README.md).

## Get the cartridge

When a release is available, download the `.lnx` cartridge image from the
[releases page](https://github.com/microsoft/atarilynx/basic-m6502/releases), or build
one from source below. The Lynx boot ROM `LYNXBOOT.IMG` is not included in this repository.

To run the cartridge in Gearlynx, configure a Lynx boot ROM in the emulator,
then open the `.lnx` file:

```bash
gearlynx build/basic.lnx
```

The cartridge and serial transfers have been tested on real Lynx hardware.
For emulator setup, serial connections and loading games, see the
[testing guide](docs/testing.md) and [known limitations](docs/future-work.md).

## Build from source

Open the repository in its dev container, or install Python, vamos, the Epyx
SDK and `epyx-encrypt` as described in the [toolchain guide](docs/toolchain.md).
Then run:

```bash
./build.sh
```

The cartridge is written to `build/basic.lnx`; `build/basic.rom` is the
unencrypted development image. Build output is ignored by Git.

## Explore

- [Overview and memory map](docs/overview.md)
- [Documentation index](docs/README.md)
- [Games and loading instructions](games/README.md)
- [Testing and hardware setup](docs/testing.md)
- [Historical overview of Microsoft BASIC](docs/microsoft-basic-history.md)

## License

See [LICENSE](LICENSE) for the repository license. The Lynx boot ROM is not
distributed here; third-party tools and materials may have separate rights.
