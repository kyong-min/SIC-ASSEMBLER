#!/bin/sh
set -eu
base_results=${SIC_SAMPLE_RESULTS:-results/host-samples}
xe_results=${SIC_XE_RESULTS:-results/xe}
mkdir -p "$xe_results"
./build/sicxe samples/xe/features.asm "$xe_results/features"
diff -u tests/xe-features.obj.expected "$xe_results/features.obj"
./build/sicxe tests/xe-registers.asm "$xe_results/registers"
diff -u tests/xe-registers.obj.expected "$xe_results/registers.obj"
for name in range invalid; do
    if ./build/sicxe "tests/xe-$name.asm" "$xe_results/$name"; then
        echo "FAIL: XE $name accepted" >&2; exit 1
    else
        status=$?
        test "$status" -eq 1
    fi
    test ! -s "$xe_results/$name.obj"
    diff -u "tests/xe-$name.errors.expected" "$xe_results/$name.errors.txt"
done
for name in pcplus pcminus basemax; do
    ./build/sicxe "tests/xe-$name.asm" "$xe_results/$name"
    diff -u "tests/xe-$name.obj.expected" "$xe_results/$name.obj"
done
# Bonus mode must not change basic SIC encoding.
sh scripts/check_samples.sh "$base_results" > "$xe_results/base-regression.txt" 2>&1
echo 'PASS: XE formats 1/2/3/4, immediate/indirect/index, PC/base, M records, errors; 3 base samples unchanged'
