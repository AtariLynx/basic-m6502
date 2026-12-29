#!/usr/bin/env bash
# Make an Amiga floppy image with the art and src folders.
#
#   mkadf.sh [output.adf]        default: build/basic.adf
#
# An existing image is replaced, including files saved to it on the Amiga.
# The disk is OFS, which every Kickstart can read.
#
# Requirements: xdftool (pip install amitools).
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
ADF=${1:-$ROOT/build/basic.adf}

mkdir -p "$(dirname "$ADF")"
xdftool -f "$ADF" create + format LynxBasic ofs \
    + write "$ROOT/art" + write "$ROOT/src"
xdftool "$ADF" info
echo "== wrote $ADF"
