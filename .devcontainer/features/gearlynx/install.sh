#!/usr/bin/env bash
# Dev container feature: Gearlynx Atari Lynx emulator.
set -euo pipefail

GEARLYNX_VERSION="${GEARLYNX_VERSION:-${VERSION:-1.2.40}}"
UBUNTU_VERSION="${UBUNTUVERSION:-auto}"
GEARLYNX_PORTABLE="${PORTABLE:-true}"

# Determine architecture and Ubuntu version for downloading the correct Gearlynx package
case "$(uname -m)" in
    x86_64)  ARCH=x64 ;;
    aarch64|arm64) ARCH=arm64 ;;
    *) echo "Unsupported architecture $(uname -m)"; exit 1 ;;
esac
if [ "$UBUNTU_VERSION" = "auto" ]; then
    OS_VERSION_ID=$(. /etc/os-release && echo "${VERSION_ID:-}")
    case "$OS_VERSION_ID" in
        26.*) UBUNTU_VERSION=26.04 ;;
        *)    UBUNTU_VERSION=24.04 ;;
    esac
fi

# Install dependencies for Gearlynx on Ubuntu
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends ca-certificates curl unzip libsdl3-0 libgl1 libegl1
rm -rf /var/lib/apt/lists/*

# Download and install Gearlynx
ZIP="Gearlynx-${GEARLYNX_VERSION}-desktop-ubuntu${UBUNTU_VERSION}-${ARCH}.zip"
URL="https://github.com/drhelius/Gearlynx/releases/download/${GEARLYNX_VERSION}/${ZIP}"
TMP=$(mktemp -d)
echo "Downloading $URL"
curl -fsSL -o "$TMP/$ZIP" "$URL"

INSTALL_DIR=/opt/gearlynx
rm -rf "$INSTALL_DIR"
mkdir -p "$INSTALL_DIR"
unzip -q "$TMP/$ZIP" -d "$INSTALL_DIR"
rm -rf "$TMP"
chmod +x "$INSTALL_DIR/gearlynx"

if [ "$GEARLYNX_PORTABLE" = "true" ]; then
    # Portable mode stores configuration beside the binary.
    touch "$INSTALL_DIR/portable.ini"
    chmod -R a+rwX "$INSTALL_DIR"
fi

ln -sf "$INSTALL_DIR/gearlynx" /usr/local/bin/gearlynx

/usr/local/bin/gearlynx --version || true
