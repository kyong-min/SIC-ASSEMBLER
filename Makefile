CC = cc
CFLAGS = -std=c11 -Wall -Wextra -Wpedantic -O2
SOURCES = src/pass1/box_control.c src/pass1/box_parse.c src/pass1/box_locctr.c src/pass1/box_symtab.c

.PHONY: all bonus check check-bonus clean
all: build/pass1 build/pass2
build/pass1: $(SOURCES) src/pass1/pass1.h
	mkdir -p build
	$(CC) $(CFLAGS) $(SOURCES) -o $@
build/pass2: src/pass2/box_control.c src/pass2/box_encode.c src/pass2/box_records.c src/pass2/pass2.h
	mkdir -p build
	$(CC) $(CFLAGS) src/pass2/box_control.c src/pass2/box_encode.c src/pass2/box_records.c -o $@
build/sic-emu: src/emulator/main.c src/emulator/loader.c src/emulator/cpu.c src/emulator/sic.h
	mkdir -p build
	$(CC) $(CFLAGS) src/emulator/main.c src/emulator/loader.c src/emulator/cpu.c -o $@
build/sicxe-emu: src/emulator-xe/main.c src/emulator-xe/loader.c src/emulator-xe/cpu.c src/emulator-xe/xesic.h
	mkdir -p build
	$(CC) $(CFLAGS) src/emulator-xe/main.c src/emulator-xe/loader.c src/emulator-xe/cpu.c -o $@
bonus: all build/sic-emu build/sicxe build/sicxe-emu
build/sicxe: src/xe/main.c src/xe/encode.c src/xe/opcodes.c src/xe/xe.h src/pass1/box_parse.c src/pass1/box_locctr.c src/pass1/pass1.h src/pass2/box_records.c src/pass2/pass2.h
	mkdir -p build
	$(CC) $(CFLAGS) src/xe/main.c src/xe/encode.c src/xe/opcodes.c src/pass1/box_parse.c src/pass1/box_locctr.c src/pass2/box_records.c -o $@
check-bonus: bonus check
	sh tests/check_emulator.sh
	sh tests/check_xe.sh
	sh tests/check_emulator_xe.sh
check: all
	sh tests/check_pass1.sh
	sh tests/check_pass2.sh
clean:
	rm -f build/pass1 build/pass2 build/sic-emu build/sicxe build/sicxe-emu
