#!/bin/sh
set -eu
xe_emu_results=${SIC_XE_EMU_RESULTS:-results/xe-emu}
mkdir -p "$xe_emu_results"

# assemble existing samples
for name in xe_immediate xe_format2 xe_shift xe_indirect xe_indexed xe_subroutine; do
    ./build/sicxe "samples/xe/${name}.asm" "$xe_emu_results/${name}"
done
./build/sicxe samples/xe/features.asm "$xe_emu_results/features"

# assemble new run samples
for name in run_subroutine run_sum run_base; do
    ./build/sicxe "samples/xe/run/${name}.asm" "$xe_emu_results/${name}"
done

# --- normal execution tests ---
./build/sicxe-emu "$xe_emu_results/xe_immediate.obj"  1000 0015 3 > "$xe_emu_results/xe_immediate.txt"
diff -u tests/emulator-xe-immediate.expected   "$xe_emu_results/xe_immediate.txt"

./build/sicxe-emu "$xe_emu_results/xe_format2.obj"    1000 0018 3 > "$xe_emu_results/xe_format2.txt"
diff -u tests/emulator-xe-format2.expected    "$xe_emu_results/xe_format2.txt"

./build/sicxe-emu "$xe_emu_results/xe_shift.obj"      1000 000D 3 > "$xe_emu_results/xe_shift.txt"
diff -u tests/emulator-xe-shift.expected      "$xe_emu_results/xe_shift.txt"

./build/sicxe-emu "$xe_emu_results/xe_indirect.obj"   1000 0015 3 > "$xe_emu_results/xe_indirect.txt"
diff -u tests/emulator-xe-indirect.expected   "$xe_emu_results/xe_indirect.txt"

./build/sicxe-emu "$xe_emu_results/xe_indexed.obj"    1000 001F 3 > "$xe_emu_results/xe_indexed.txt"
diff -u tests/emulator-xe-indexed.expected    "$xe_emu_results/xe_indexed.txt"

echo 'PASS: XE immediate, format2, shift, indirect, indexed'

# --- step limit exceeded tests ---
if ./build/sicxe-emu "$xe_emu_results/xe_subroutine.obj" 100 > "$xe_emu_results/xe_subroutine.txt" 2>&1; then
    echo "FAIL: xe_subroutine should have exceeded step limit" >&2; exit 1
fi
test "$(cat "$xe_emu_results/xe_subroutine.txt")" = 'step limit exceeded'

if ./build/sicxe-emu "$xe_emu_results/features.obj" 500 > "$xe_emu_results/features.txt" 2>&1; then
    echo "FAIL: features should have exceeded step limit" >&2; exit 1
fi
test "$(cat "$xe_emu_results/features.txt")" = 'step limit exceeded'

echo 'PASS: xe_subroutine and features correctly exceed step limit'

# --- new run samples ---
./build/sicxe-emu "$xe_emu_results/run_subroutine.obj" 1000 0019 3 > "$xe_emu_results/run_subroutine.txt"
diff -u tests/emulator-xe-run_subroutine.expected "$xe_emu_results/run_subroutine.txt"

./build/sicxe-emu "$xe_emu_results/run_sum.obj"        1000 0023 3 > "$xe_emu_results/run_sum.txt"
diff -u tests/emulator-xe-run_sum.expected        "$xe_emu_results/run_sum.txt"

./build/sicxe-emu "$xe_emu_results/run_base.obj"       1000 0BC5 3 > "$xe_emu_results/run_base.txt"
diff -u tests/emulator-xe-run_base.expected       "$xe_emu_results/run_base.txt"

echo 'PASS: run_subroutine (STL/JSUB/LDL), run_sum (X+=3 loop), run_base (BASE-relative)'
