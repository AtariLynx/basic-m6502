#!/usr/bin/env bash
# Build Microsoft BASIC for the Atari Lynx.
#
# Produces in build/:
#   basic.bin        HandyAsm output, $0400-..., input for HandyROM
#   basic.lst        listing
#   handy/basic.sym  symbols in HandyAsm's own format, for Handebug
#   basic.sym        the same as text, auto-loaded by Gearlynx next to basic.lnx
#   basic.rom        128K HandyROM image, unencrypted (Howard/Handebug style)
#   basic.lyx        the same with the Epyx encrypted boot block
#   basic.lnx        basic.lyx with a 64 byte .lnx header for emulators
#
# Options: --serial --lcd --keyboard select driver features (default: all
# three), --minimal selects none.
#
# Requirements: python3 and the dev container features vamos, epyx-sdk (asm,
# handyrom, /opt/epyx) and epyx-encryption (epyx-encrypt), see docs/toolchain.md.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")" && pwd)
cd "$ROOT"
mkdir -p build build/handy

features=()
default_features=1
while [ "$#" -gt 0 ]; do
    case "$1" in
        --serial) features+=(SERIAL); default_features=0 ;;
        --lcd) features+=(LCD); default_features=0 ;;
        --keyboard) features+=(KEYBOARD); default_features=0 ;;
        --minimal) default_features=0 ;;
        *) echo "Unknown option: $1" >&2; exit 2 ;;
    esac
    shift
done
if [ "$default_features" -eq 1 ]; then
    features=(SERIAL LCD KEYBOARD)
fi
# basic.src includes what is not mentioned, so switch the others off
asm_flags=()
for feature in SERIAL LCD KEYBOARD; do
    case " ${features[*]} " in
        *" $feature "*) asm_flags+=("+D$feature=1") ;;
        *) asm_flags+=("+D$feature=0") ;;
    esac
done

echo "== translate m6502.asm -> src/m6502.src"
python3 tools/m10toasm.py m6502.asm src/m6502.src

echo "== generate font"
python3 tools/mkfont.py src/font4x6.src

echo "== assemble basic.src"
# a leading / is the parent directory in AmigaDOS
(cd src && asm basic.src "${asm_flags[@]}" +O/build/basic.bin +L/build/basic.lst +S/build/handy/basic.sym)
python3 tools/sym2txt.py build/handy/basic.sym build/basic.sym

echo "== assemble title.src"
(cd src && asm title.src +O/build/title.bin)

echo "== HandyROM image"
# basic.hsf needs src:, which the handyrom command does not define
(cd build && vamos -q -c /opt/epyx/vamosrc -V "src:$ROOT/src" -- handyrom src:basic.hsf)

echo "== encrypted boot block"
epyx-encrypt build/basic.rom build/basic.lyx
python3 tools/mklynx.py build/basic.lyx build/basic.lnx

echo "== done"
ls -l build/basic.rom build/basic.lnx
