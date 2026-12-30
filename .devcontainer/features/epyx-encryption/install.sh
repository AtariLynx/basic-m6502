#!/bin/sh
# Installs the Epyx cartridge encryption and the epyx-encrypt command.
set -e
cd "$(dirname "$0")"

rm -rf /opt/epyx-encryption
mkdir -p /opt/epyx-encryption
cp -R doit keyfiles /opt/epyx-encryption
chmod -R a+rX /opt/epyx-encryption
install -m 755 epyx-encrypt /usr/local/bin/epyx-encrypt
