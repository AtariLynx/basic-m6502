#!/usr/bin/env bash
# Run one of the Epyx Handy development tools (Amiga executables in this
# directory) under vamos, the AmigaOS emulator from amitools.
#
#   run-handy.sh <tool> [arguments...]
#
# Volumes (AmigaDOS style names usable in paths and .IN directives):
#   handy:  tools/handy   6502:  src   src:  src   build:  build   sim:  tools/lynx/sim
#   basic:  the project root
# The current directory of the Amiga process is basic:build unless HANDY_CWD is
# set.  Paths starting with "/" (the parent directory, as in basic.hsf) only
# work from a directory inside basic:, the other volumes have no parent.
#
# The assembler is run as "asm-vamos", a copy of asm with a 2 byte patch that
# skips the "lines per hour" statistic printed after a successful assembly:
# HandyAsm measures elapsed time by counting VBLANK interrupts, which vamos
# does not deliver, and divides by zero when more than 500 lines assembled
# without errors.  The patch is applied by tools/lynx/patch-asm.py.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
TOOL=$1; shift
mkdir -p "$ROOT/build"
if [ "$TOOL" = "asm" ]; then
    if [ ! -f "$ROOT/build/asm-vamos" ] || [ "$ROOT/tools/handy/asm" -nt "$ROOT/build/asm-vamos" ]; then
        python3 "$ROOT/tools/lynx/patch-asm.py" "$ROOT/tools/handy/asm" "$ROOT/build/asm-vamos"
    fi
    BIN="build:asm-vamos"
else
    BIN="handy:$TOOL"
fi
exec vamos -q \
    -V "basic:$ROOT" \
    -V "handy:$ROOT/tools/handy" \
    -V "6502:$ROOT/src" \
    -V "src:$ROOT/src" \
    -V "build:$ROOT/build" \
    -V "sim:$ROOT/tools/lynx/sim" \
    --cwd "${HANDY_CWD:-basic:build}" \
    "$BIN" "$@"
