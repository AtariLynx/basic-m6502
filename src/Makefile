# Epyx make: run in this directory after setting the assigns described in
# docs/toolchain.md.  /build is the build directory next to this one ("/" is
# the parent directory on the Amiga); it must exist.

DRIVERVARS = drivers/lcd.var drivers/serial.var drivers/keyboard.var
DRIVERS = drivers/lcd.src drivers/serial.src keyboard.src
GENERATED = m6502.src m6502-nodisk.src font4x6.src
TITLESPRITES = sprites/boottitle.src sprites/bootpal.src
FLAGS = +DSERIAL=1 +DLCD=1 +DKEYBOARD=1

rom: /build/basic.rom

assemble: /build/basic.bin /build/title.bin

/build/basic.rom: /build/basic.bin /build/title.bin basic.hsf cartdefs.i
	handy:handyrom src:basic.hsf

/build/basic.bin: basic.src include/harddefs.i $(DRIVERVARS) $(DRIVERS) $(GENERATED)
	handy:asm basic.src $(FLAGS) +O/build/basic.bin +L/build/basic.lst +S/build/basic.hsym

/build/title.bin: title.src include/harddefs.i $(TITLESPRITES)
	handy:asm title.src +O/build/title.bin
