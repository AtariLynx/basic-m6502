# Microsoft BASIC M6502 on the Atari Lynx — documentation

This folder documents the port of Microsoft BASIC M6502 V1.1 (the 1978 source
in [`m6502.asm`](../m6502.asm), which is left untouched) to the Atari Lynx.
BASIC runs on the Lynx's 65C02 and talks to the user over the ComLynx serial
port; a small text console on the LCD mirrors the dialogue.

| Document | Content |
| --- | --- |
| [overview.md](overview.md) | What was built, how the pieces fit, memory map, quick start |
| [microsoft-basic-history.md](microsoft-basic-history.md) | Historical overview of the original Microsoft BASIC source |
| [decisions.md](decisions.md) | Decision log: every non-obvious choice and why |
| [toolchain.md](toolchain.md) | Running the original Epyx Amiga tools (HandyAsm, HandyROM) on Linux with vamos; the HandyAsm patch |
| [translation.md](translation.md) | How `m6502.asm` (PDP-10 MACRO-10 syntax) is translated to HandyAsm syntax, and the Lynx configuration of BASIC |
| [lynx-driver.md](lynx-driver.md) | The Lynx side: serial driver, LCD console, BASIC I/O hooks, LOAD/SAVE |
| [cartridge.md](cartridge.md) | ROM layout, Epyx boot block and its encryption, `.lnx` / `.rom` outputs |
| [handycraft.md](handycraft.md) | Using HandyCraft, the Epyx sprite tool for the Amiga: running it, commands, source output, display emulation |
| [testing.md](testing.md) | Running and testing: the py65 simulator, Gearlynx (headless, or on the PC with programs sent from the dev container), real hardware |
| [../games/README.md](../games/README.md) | DEAD CENTER and METEOR RUN, games in BASIC: loading and playing them, how they use the hardware |
| [insights.md](insights.md) | Things learned along the way (hardware quirks, tool quirks, source archaeology) |
| [future-work.md](future-work.md) | Known limitations and ideas |

Reference material used throughout (always preferred over emulator-bundled
documentation, as requested):

- Handy development kit sources: <https://github.com/AtariLynx/handy-devkit>
- Handy documentation (programmer's guide, HandyAsm, HandyROM, cartridge boot): <https://github.com/AtariLynx/handy-docs>
- Handy Amiga disk images (source of the `asm` binary): <https://github.com/AtariLynx/handy-amiga>
- Handy cartridge encryption system (boot block source, private key): <https://github.com/AtariLynx/handy-encryption>
- Gearlynx emulator and MCP server: <https://github.com/drhelius/Gearlynx>
