#!/bin/sh
set -eu
base_results=${SIC_SAMPLE_RESULTS:-results/host-samples}
emulator_results=${SIC_EMULATOR_RESULTS:-results/emulator}
mkdir -p "$emulator_results"
sh scripts/check_samples.sh "$base_results" > "$emulator_results/base-regression.txt" 2>&1
./build/sic-emu "$base_results/01_basic/pass2.obj" 1000 100C 3 > "$emulator_results/basic.txt"
./build/sic-emu "$base_results/02_index/pass2.obj" 1000 201B 3 > "$emulator_results/index.txt"
./build/sic-emu "$base_results/03_storage/pass2.obj" 1000 0 14 > "$emulator_results/storage.txt"
for name in basic index storage; do
    diff -u "tests/emulator-$name.expected" "$emulator_results/$name.txt"
done
if ./build/sic-emu "$base_results/02_index/pass2.obj" 2 > "$emulator_results/limit.txt" 2>&1; then exit 1; fi
test "$(cat "$emulator_results/limit.txt")" = 'step limit exceeded'
# Length/content mismatch must be rejected by the loader.
printf 'H^BAD   ^001000^000003\nT^001000^03^4C00\nE^001000\n' > "$emulator_results/malformed.obj"
if ./build/sic-emu "$emulator_results/malformed.obj" > "$emulator_results/malformed.txt" 2>&1; then exit 1; fi
test "$(cat "$emulator_results/malformed.txt")" = 'invalid SIC H/T/E object'
echo 'PASS: SIC emulator registers/memory, step limit, malformed object; 3 base samples unchanged'
for name in ops io; do
    ./build/pass1 "tests/emulator-$name.asm" "$emulator_results/${name}1"
    ./build/pass2 "$emulator_results/${name}1" "$emulator_results/${name}2"
done
./build/sic-emu "$emulator_results/ops2.obj" 1000 4C C > "$emulator_results/ops.txt"
diff -u tests/emulator-ops.expected "$emulator_results/ops.txt"
printf Q | ./build/sic-emu "$emulator_results/io2.obj" > "$emulator_results/io.txt"
diff -u tests/emulator-io.expected "$emulator_results/io.txt"
echo 'PASS: arithmetic, signed compare, branch, JSUB/RSUB, LDL/STL, bitwise, SW, stdin/stdout devices'
