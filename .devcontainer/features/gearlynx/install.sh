#!/usr/bin/env bash
# Dev container feature: Gearlynx Atari Lynx emulator.
set -euo pipefail

VERSION="${VERSION:-1.2.40}"
UBUNTUVERSION="${UBUNTUVERSION:-auto}"

case "$(uname -m)" in
    x86_64)  ARCH=x64 ;;
    aarch64|arm64) ARCH=arm64 ;;
    *) echo "Unsupported architecture $(uname -m)"; exit 1 ;;
esac

if [ "$UBUNTUVERSION" = "auto" ]; then
    # (read in a subshell: os-release defines VERSION, which would clobber ours)
    OS_VERSION_ID=$(. /etc/os-release && echo "${VERSION_ID:-}")
    case "$OS_VERSION_ID" in
        26.*) UBUNTUVERSION=26.04 ;;
        *)    UBUNTUVERSION=24.04 ;;
    esac
fi

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends ca-certificates curl unzip libsdl3-0 libgl1 libegl1
rm -rf /var/lib/apt/lists/*

ZIP="Gearlynx-${VERSION}-desktop-ubuntu${UBUNTUVERSION}-${ARCH}.zip"
URL="https://github.com/drhelius/Gearlynx/releases/download/${VERSION}/${ZIP}"
TMP=$(mktemp -d)
echo "Downloading $URL"
curl -fsSL -o "$TMP/$ZIP" "$URL"

INSTALL_DIR=/opt/gearlynx
rm -rf "$INSTALL_DIR"
mkdir -p "$INSTALL_DIR"
unzip -q "$TMP/$ZIP" -d "$INSTALL_DIR"
rm -rf "$TMP"
chmod +x "$INSTALL_DIR/gearlynx"
# portable mode keeps configuration beside the binary; make it writable for everyone
touch "$INSTALL_DIR/portable.ini"
chmod -R a+rwX "$INSTALL_DIR"

cat > /usr/local/bin/gearlynx <<SCRIPT
#!/usr/bin/env bash
exec $INSTALL_DIR/gearlynx "\$@"
SCRIPT
chmod +x /usr/local/bin/gearlynx

/usr/local/bin/gearlynx --version || true
