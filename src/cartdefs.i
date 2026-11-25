* === cartdefs.i ============================================================
*
* Cartridge definitions for the BASIC ROM  --  used by HandyAsm, HandyROM and
* the boot block (boot/boot.src).  Based on 6502:examples/cartdefs.i.
*
* ===========================================================================

* File numbers (arguments of the HandyROM FILE directive)
TITLE_FILE		.EQU	0	; boot screen, loaded at $2400 by the boot block
MAIN_FILE		.EQU	1	; the BASIC interpreter and Lynx driver, run at $0400

* Layout of a directory entry
ROMDIR_PAGE		.EQU	0	; required
ROMDIR_OFFSET		.EQU	1	; required
ROMDIR_FLAG		.EQU	3
ROMDIR_DEST		.EQU	4
ROMDIR_SIZE		.EQU	6	; required
ROMDIR_ENTRY_SIZE	.EQU	8	; required

* The directory follows the 410 byte encrypted boot block
ROM_HEADER_SIZE		.EQ	410

ROMFILE_ALIGN		.EQU	1

* 128K cartridge, 256 pages of 512 bytes.  Also used by the boot block build;
* HandyROM does not know #IFNDEF, so this is the single definition.
ROMSIZE			.EQU	$100*512

* Colour written to the palette while the boot block runs
ROM_SCREENBLANK_VALUE	.EQU	$00

ROMPAGECOUNT		.EQU	256

* --------------------------------------------------------------------------
* Derived values, do not edit
ROMPAGESIZE		.EQU	ROMSIZE/ROMPAGECOUNT
ROMDIR_FILE0_PAGE	.EQU	ROM_HEADER_SIZE/ROMPAGESIZE
ROMDIR_FILE0_OFFSET	.EQU	ROM_HEADER_SIZE-{ROMDIR_FILE0_PAGE*ROMPAGESIZE}
ROMDIR_FILE1_LOC	.EQU	ROM_HEADER_SIZE+ROMDIR_ENTRY_SIZE
ROMDIR_FILE1_PAGE	.EQU	ROMDIR_FILE1_LOC/ROMPAGESIZE
ROMDIR_FILE1_OFFSET	.EQU	ROMDIR_FILE1_LOC-{ROMDIR_FILE0_PAGE*ROMPAGESIZE}
* --------------------------------------------------------------------------
