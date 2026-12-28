#!/usr/bin/env bash
# Build Microsoft BASIC for the Atari Lynx.
#
# Produces in build/:
#   basic.bin        HandyAsm output, $0400-..., input for HandyROM
#   basic.lst        listing
#   basic.hsym       HandyAsm (Handebug) symbol file
#   basic.sym        the same as text, auto-loaded by Gearlynx next to basic.lnx
#   basic.rom        128K HandyROM image, unencrypted (Howard/Handebug style)
#   basic_enc.rom    the same with the Epyx encrypted boot block
#   basic.lnx        basic_enc.rom with a 64 byte .lnx header for emulators
#
# Options: --serial --lcd --keyboard --gamedrive select driver features (default:
# all four), --minimal selects none; --linked-title builds the boot screen from
# titlelinked.src (three packed sprites) instead of title.src (one picture).
#
# Requirements: python3, vamos (pip install amitools machine68k greenlet).
set -euo pipefail
ROOT=$(cd "$(dirname "$0")" && pwd)
cd "$ROOT"
mkdir -p build build/boot
RUN="$ROOT/tools/handy/run-handy.sh"

features=()
default_features=1
title=title.src
while [ "$#" -gt 0 ]; do
    case "$1" in
        --serial) features+=(SERIAL); default_features=0 ;;
        --lcd) features+=(LCD); default_features=0 ;;
        --keyboard) features+=(KEYBOARD); default_features=0 ;;
        --gamedrive) features+=(GAMEDRIVE); default_features=0 ;;
        --minimal) default_features=0 ;;
        --linked-title) title=titlelinked.src ;;
        *) echo "Unknown option: $1" >&2; exit 2 ;;
    esac
    shift
done
if [ "$default_features" -eq 1 ]; then
    features=(SERIAL LCD KEYBOARD GAMEDRIVE)
fi
asm_flags=()
for feature in "${features[@]}"; do
    asm_flags+=("+D$feature=1")
done

echo "== translate m6502.asm -> build/m6502-full.src"
python3 tools/lynx/m10toasm.py m6502.asm build/m6502-full.src
echo "== translate m6502.asm -> build/m6502-nodisk.src"
python3 tools/lynx/m10toasm.py m6502.asm build/m6502-nodisk.src --define DISKO=0

echo "== generate font"
python3 tools/lynx/mkfont.py src/font4x6.src

echo "== generate boot screen"
python3 tools/lynx/mktitle.py src --iff art/boot

echo "== assemble basic.src"
HANDY_CWD=src: "$RUN" asm basic.src "${asm_flags[@]}" +Obuild:basic.bin +Lbuild:basic.lst +Sbuild:basic.hsym
python3 tools/lynx/sym2txt.py build/basic.hsym build/basic.sym

echo "== assemble $title"
HANDY_CWD=src: "$RUN" asm "$title" +Obuild:title.bin

echo "== HandyROM image"
"$RUN" handyrom src:basic.hsf

echo "== boot block"
python3 tools/lynx/mklynx.py romdir build/basic.rom build/boot
cp src/boot/boot.src src/cartdefs.i src/include/harddefs.i build/boot/
HANDY_CWD=build:boot "$RUN" asm boot.src +S
python3 tools/lynx/mklynx.py encrypt build/basic.rom build/boot/boot.bin build/boot/boot2.bin build/basic_enc.rom
python3 tools/lynx/mklynx.py lnx build/basic_enc.rom build/basic.lnx

echo "== done"
ls -l build/basic.rom build/basic.lnx
