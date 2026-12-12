# Driver modularization handoff

## Goal and agreed behavior

Modularize the Lynx BASIC driver without changing the original
[`m6502.asm`](../m6502.asm) or the behavior of the existing full build.
Driver selection is now implemented; the host integration and detailed
size measurements described below remain future work.

- Isolate GameDrive LOAD/SAVE, LCD text console, on-screen keyboard and
  ComLynx serial support into separately includable source modules, including
  their feature-specific variables. The keyboard already has a separate
  [source file](../src/keyboard.src), but its variables, initialization and
  integration are still in the driver. **Implemented**: assembly switches
  select the modules and their variables.
- Select features with actual compile/assembly flags, not source constants.
  With every option omitted, provide the smallest practical BASIC kernel for
  embedding in another program. Keep the existing full-featured build as the
  default build script behavior. **Implemented** for the cartridge driver;
  the minimal build still depends on debugger I/O and fixed memory layout.
- The keyboard requires the LCD console. Reject an invalid combination
  explicitly or otherwise make that dependency clear at build time. **Implemented.**
- Keep GameDrive's serial fallback when serial is enabled. If GameDrive
  cannot be opened and serial is disabled, report an error rather than
  pretending the operation succeeded. **Implemented.**
- When both LCD and serial are enabled, continue mirroring output to both.
  When only one is enabled, output goes to that device. **Implemented.**
- The embedding program supplies a **plain-text, line-numbered BASIC listing**
  in memory and transfers control to the kernel to execute it. Feeding the
  listing through BASIC's existing parser was suggested and accepted; do not
  require the host to construct tokenized program memory.
- Report the sizes of every includable option and of the smallest BASIC
  driver/kernel and interpreter. Explain shared dependencies and measure code,
  padding, and RAM separately so the figures are reproducible and meaningful.

The host integration was discussed, but its exact calling convention, memory
buffer bounds, error reporting, and return/control-transfer contract were not
specified. Propose a safe interface and clarify any consequential choices
with the user. BASIC resets its stack, so a simple `JSR`/`RTS` wrapper is not
sufficient. With all hardware I/O absent, the host must supply any necessary
I/O hooks; do not silently discard output or block indefinitely.

## Current state

The switches and build options are documented in
[`lynx-driver.md`](lynx-driver.md#selecting-drivers).

The modularization prerequisite was a change to
[`m10toasm.py`](../tools/lynx/m10toasm.py): translating with
`--define DISKO=0` now omits the Apple LOAD/SAVE routines as well as their
keywords and dispatch entries. Previously the generated code retained
unresolved tape hooks. This is a **translator option**, not yet the requested
driver compile flag by itself. The build now generates both interpreter
variants, selected by the driver flags. The focused regression
test is [`test_m10toasm.py`](../tools/lynx/test_m10toasm.py).

[`m6502.src`](../src/m6502.src) is generated from `m6502.asm`; modify the
translator, not just the generated file, if the interpreter's conditional
assembly or integration must change. The original source has not been
modified. Preserve the existing Lynx input hook, Apple-compatible SAVE/LOAD
translation and `PUSHF` page-boundary guards when applicable; see
[translation.md](translation.md).

## Dependencies and integration hazards

- [`basic.src`](../src/basic.src) combines startup, I/O hooks, feature
  variables, interrupt handling, tape dispatch, GameDrive, LCD code and
  tables. `keyboard.src` calls LCD drawing, scrolling and clear routines.
- Both the keyboard and GameDrive timeout logic use `Frames`, advanced by the
  vertical-blank interrupt. Serial receive shares the interrupt handler.
  Keep the necessary timer/IRQ support when either feature needs it, including
  configurations without LCD output.
- GameDrive and serial LOAD/SAVE share tape framing, checksum and error
  handling. `TapeRec`, `TapePut`, `TapeIn` and `TapeEnd` currently dispatch
  between them; the full configuration must retain its current fallback and
  error behavior. The serial receive buffer and optional debugger mailbox
  also participate in input. Preserve the full build's debugger behavior.
- The generated interpreter expects `OUTCH`, `CQINCH`, `ISCNTC`, `CZGETL`
  and `RAMLOC`; with LOAD/SAVE enabled it also expects `CQCOUT`, `CQCSIN`,
  `A1L` and `A2L`. Coordinate interpreter generation with feature selection:
  no-options assembly must not retain unavailable tape hooks or dead commands.
- `INIT` and `STKINI` reset the CPU stack; BASIC also owns fixed zero-page,
  stack and input-buffer addresses. `INIT` creates an empty program, so
  copying a listing into BASIC's program space before initialization will not
  by itself execute it. Define RAM ownership, memory limits, initialization,
  input sequencing and host control transfer explicitly. Avoid unintended
  memory probing or overwriting host memory.
- The current driver fixes its code at `$0400`, the interpreter at `$1000`,
  and the display buffer at `$DC00`. The loadable cartridge image includes
  the gap between driver and interpreter. A genuinely small embeddable
  configuration needs its layout and host integration measured, not just
  feature code hidden behind flags.

## Last verified baseline

On 2026-12-11, `./build.sh` completed, the translation unit test passed,
and the resulting `build/basic.lnx` booted in Gearlynx and produced `4` for
`PRINT 2+2`. The py65 simulator also executed a short numbered program.
Three existing octal-radix warnings were emitted by the translator.

Measurements from HandyAsm object blocks, **before modularization**:

| Component | Bytes | Scope |
| --- | ---: | --- |
| Interpreter, default with SAVE/LOAD | 8,354 | Emitted code/data at `$1000`–`$30A1` |
| Interpreter, `DISKO=0` | 8,234 | Emitted code/data at `$1000`–`$3029` |
| Full Lynx driver | 2,012 | Emitted code/data at `$0400`–`$0BDB` |
| Full loadable image | 11,426 | `$0400`–`$30A1`, including the gap |

These are not feature-by-feature sizes or a minimal embedded driver. The
interpreter also emits 70 page-zero initialization bytes, which the
cartridge build drops; runtime reservations such as zero page, stack, input,
serial ring buffer and LCD framebuffer are not included in the table.

## Suggested implementation and validation

1. **Done:** Establish an assembler-flag interface and a build matrix; preserve the
   default build and make invalid dependencies fail explicitly. Isolate
   feature-specific code, constants, storage, initialization, IRQ logic and
   tables without leaving disabled hardware access behind.
2. **Done:** Coordinate the flags with interpreter generation, including token tables
   and SAVE/LOAD hooks. Avoid a build design where generating one variant
   silently invalidates another. Account for the fact that both
   `build.sh` and `tools/lynx/sim/build-sim.sh` regenerate `m6502.src`.
3. Implement and document the host-facing plain-text listing interface,
   including bounded input, startup, completion/error control transfer,
   memory ownership, and I/O requirements. Test normal completion and errors.
4. Assemble and exercise the full build, no-options build, LCD-only,
   serial-only, LCD+keyboard, GameDrive without serial, and full GameDrive
   with serial fallback. Reject keyboard-without-LCD. Test LOAD/SAVE success
   and error paths where enabled, as well as the no-LOAD/SAVE interpreter.
   Do not assume a successful assembly proves runtime behavior.
5. Measure each option as a reproducible incremental build, identifying any
   shared timing, I/O or tape code and the baseline used for the difference.
   Distinguish assembled code/data, image gaps, and reserved runtime RAM.

Useful existing commands:

```sh
./build.sh
python3 -m unittest tools.lynx.test_m10toasm
printf '45000\n\n10 PRINT 2+2\n20 END\nRUN\n' |
  tools/lynx/sim/build-sim.sh -i - --quiet
```

See [testing.md](testing.md) for Gearlynx and hardware procedures, including
GameDrive round trips and failure cases. Tests involving actual serial
hardware should be reported separately from emulator tests. Update the driver,
translation, build and testing documentation to match the final interface.
