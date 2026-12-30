#!/usr/bin/env bash
# Assemble the py65 simulator harness around the translated BASIC and run it.
#   tools/sim/build-sim.sh [simbasic.py arguments...]
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
python3 "$ROOT/tools/m10toasm.py" "$ROOT/m6502.asm" "$ROOT/src/m6502.src" >/dev/null
# sim.src needs src:, which the asm command does not define
(cd "$ROOT/tools/sim" && vamos -q -c /opt/epyx/vamosrc -V "src:$ROOT/src" -- asm sim.src)
python3 "$ROOT/tools/simbasic.py" "$ROOT/tools/sim/sim.bin" "$@"
