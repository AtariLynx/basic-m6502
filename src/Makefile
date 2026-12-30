# Epyx make: run in this directory after setting the assigns described in
# docs/toolchain.md.  Everything it makes stays in this directory, with the
# names the Epyx tools expect: basic.sym is the symbol file for Handebug.

DRIVERVARS = drivers/lcd.var drivers/serial.var drivers/keyboard.var
DRIVERS = drivers/lcd.src drivers/serial.src drivers/keyboard.src
TITLESPRITES = boot/boottitle.src boot/bootpal.src
FLAGS = +DSERIAL=1 +DLCD=1 +DKEYBOARD=1

rom: basic.rom

assemble: basic.bin title.bin

basic.rom: basic.bin title.bin basic.hsf cartdefs.i
	handy:handyrom src:basic.hsf

basic.bin: basic.src $(DRIVERVARS) $(DRIVERS) m6502.src font4x6.src
	handy:asm basic.src $(FLAGS) +Obasic.bin +Lbasic.lst +Sbasic.sym

title.bin: title.src $(TITLESPRITES)
	handy:asm title.src +Otitle.bin
