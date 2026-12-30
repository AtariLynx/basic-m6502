#!/usr/bin/env bash
# Dev container feature: vamos (amitools) + machine68k.
set -euo pipefail

VERSION="${VERSION:-latest}"

# Install runtime dependencies for vamos and amitools
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends \
    python3 python3-pip python3-dev build-essential
rm -rf /var/lib/apt/lists/*

PIP="python3 -m pip install --no-cache-dir --break-system-packages"

if [ "$VERSION" = "latest" ]; then
    $PIP amitools
else
    $PIP "amitools==$VERSION"
fi
# Runtime dependencies of vamos that amitools does not pull in automatically
$PIP machine68k==0.5.3 greenlet==3.5.6

# Make sure console scripts are on everybody's PATH
for tool in vamos xdftool hunktool rdbtool romtool typetool fdtool; do
    if [ -x "/usr/local/bin/$tool" ]; then
        continue
    fi
    path=$(python3 -c "import shutil; print(shutil.which('$tool') or '')")
    if [ -n "$path" ] && [ "$path" != "/usr/local/bin/$tool" ]; then
        ln -sf "$path" "/usr/local/bin/$tool"
    fi
done

vamos --help >/dev/null 2>&1 && echo "vamos installed: $(python3 -c 'import amitools,sys; print(getattr(amitools, "__version__", "ok"))')"
