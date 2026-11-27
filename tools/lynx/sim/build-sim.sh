#!/usr/bin/env bash
# Assemble the py65 simulator harness around the translated BASIC and run it.
#   tools/lynx/sim/build-sim.sh [simbasic.py arguments...]
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/../../.." && pwd)
python3 "$ROOT/tools/lynx/m10toasm.py" "$ROOT/m6502.asm" "$ROOT/src/m6502.src" >/dev/null
HANDY_CWD=sim: "$ROOT/tools/handy/run-handy.sh" asm sim.src
python3 "$ROOT/tools/lynx/simbasic.py" "$ROOT/tools/lynx/sim/sim.bin" "$@"
