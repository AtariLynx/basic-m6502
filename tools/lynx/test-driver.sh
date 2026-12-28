#!/usr/bin/env bash
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
cd "$ROOT"
mkdir -p build
dir=$(mktemp -d build/driver-test.XXXXXX)
name=${dir##*/}
trap 'rm -f "$dir/matrix.bin" "$dir/matrix.hsym" "$dir/matrix.sym" "$dir/invalid.log"; rmdir "$dir"' EXIT

python3 tools/lynx/m10toasm.py m6502.asm build/m6502-full.src
python3 tools/lynx/m10toasm.py m6502.asm build/m6502-nodisk.src --define DISKO=0

check_symbol() {
    local symbol=$1 expected=$2
    if grep -q "^$symbol EQU " "$dir/matrix.sym"; then
        [ "$expected" -eq 1 ] || { echo "unexpected $symbol" >&2; exit 1; }
    else
        [ "$expected" -eq 0 ] || { echo "missing $symbol" >&2; exit 1; }
    fi
}

for serial in 0 1; do
    for lcd in 0 1; do
        for keyboard in 0 1; do
            for gamedrive in 0 1; do
                flags=()
                [ "$serial" -eq 0 ] || flags+=(+DSERIAL=1)
                [ "$lcd" -eq 0 ] || flags+=(+DLCD=1)
                [ "$keyboard" -eq 0 ] || flags+=(+DKEYBOARD=1)
                [ "$gamedrive" -eq 0 ] || flags+=(+DGAMEDRIVE=1)
                echo "serial=$serial lcd=$lcd keyboard=$keyboard gamedrive=$gamedrive"
                if [ "$keyboard" -eq 1 ] && [ "$lcd" -eq 0 ]; then
                    if HANDY_CWD=src: tools/handy/run-handy.sh asm basic.src "${flags[@]}" >"$dir/invalid.log" 2>&1; then
                        echo "keyboard without LCD unexpectedly assembled" >&2
                        exit 1
                    fi
                    grep -q "KEYBOARD requires LCD" "$dir/invalid.log"
                    continue
                fi
                HANDY_CWD=src: tools/handy/run-handy.sh asm basic.src "${flags[@]}" \
                    "+Obuild:$name/matrix.bin" "+Sbuild:$name/matrix.hsym" >/dev/null
                python3 tools/lynx/sym2txt.py "$dir/matrix.hsym" "$dir/matrix.sym" >/dev/null
                check_symbol SerPut "$serial"
                check_symbol ConPut "$lcd"
                check_symbol KbdPoll "$keyboard"
                check_symbol GdPut "$gamedrive"
                check_symbol CQCOUT "$((serial || gamedrive))"
                check_symbol CQCSIN "$((serial || gamedrive))"
            done
        done
    done
done
if HANDY_CWD=src: tools/handy/run-handy.sh asm basic.src +DSERIAL >"$dir/invalid.log" 2>&1; then
    echo "bare +DSERIAL unexpectedly assembled" >&2
    exit 1
fi
grep -q "driver symbols must be 0 or 1" "$dir/invalid.log"
echo "Driver feature matrix passed."
