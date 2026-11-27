This repository contains the original source code of the BASIC version for 6502 processors. I want to port this to the Atari Lynx, which is an 65C02 processor. It also has serial input and output, so we can communicate with it from a command window with a terminal program for serial connections. 
The source code for the original handy development kit is located at:
https://github.com/AtariLynx/handy-devkit
The source of the sdk and its examples and include files are there in the 6502 folder.
This workspace includes the assembler and rom builder in the handy folder.
You can find all original dev-kit related documentation at https://github.com/AtariLynx/handy-docs. 
Use that as you go to source of reference. 

You can find an emulator here: https://github.com/drhelius/Gearlynx 
The emulator has an MCP server that you can use to emulate the Atari Lynx. It also has comlynx support. Even though the skills and documentation inside the gearlynx emulator is available, always prefer and prioritize the source at the devkit repo. 

Create an initial version of an Atari Lynx program that runs the 6502 version of Basic inside the Lynx, and uses the terminal connection for output of characters, and for input from a keyboard. The Lynx can output some diagnostics information, but the main BASIC output should be sent over the serial connection. 
Document all decisions and insights in a docs folder and build a devcontainer so we can run all tools safely.  
Ask any questions you have while implementing this that require my input.


