#!/bin/sh
# Installs the Epyx SDK in /opt/epyx, with the assigns of an Epyx Amiga.
set -e
cd "$(dirname "$0")"
EPYX=/opt/epyx

rm -rf $EPYX
mkdir -p $EPYX/patched
cp -R HANDY 6502 $EPYX

# asm counts elapsed time with a VBLANK interrupt server, which vamos never
# runs. After more than 500 lines it then divides by zero while printing its
# speed. The copy that vamos runs always skips that figure: the ble.b after
# "cmpi.l #500,lines" becomes bra.b.
LC_ALL=C sed 's/\x01\xf4\x00\x00\x00\x28\x6f\x2c/\x01\xf4\x00\x00\x00\x28\x60\x2c/' \
    HANDY/asm > $EPYX/patched/asm
[ "$(cmp -l HANDY/asm $EPYX/patched/asm | wc -l)" -eq 1 ] || { echo "cannot patch asm"; exit 1; }

cat > $EPYX/vamosrc <<END
[volumes]
epyx=$EPYX

[assigns]
HANDY=epyx:patched,epyx:HANDY
6502=epyx:6502

[path]
path=HANDY:
END

for tool in asm asmstrip handyrom; do
    printf '#!/bin/sh\nexec vamos -q -c %s/vamosrc -- %s "$@"\n' $EPYX $tool > /usr/local/bin/$tool
    chmod 755 /usr/local/bin/$tool
done
chmod -R a+rX $EPYX
