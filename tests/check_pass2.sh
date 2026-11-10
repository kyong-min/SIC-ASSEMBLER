#!/bin/sh
set -eu
for sample in pass2 undefined longbyte; do
    mkdir -p "results/$sample"
    ./build/pass1 "tests/$sample.asm" "results/$sample/pass1"
done
./build/pass2 results/pass2/pass1 results/pass2/pass2
diff -u tests/pass2.obj.expected results/pass2/pass2.obj
diff -u tests/pass2.listing.expected results/pass2/pass2.listing.tsv
test ! -s results/pass2/pass2.errors.txt
./build/pass2 results/longbyte/pass1 results/longbyte/pass2
diff -u tests/longbyte.obj.expected results/longbyte/pass2.obj
# Reuse an existing valid object path to verify failure invalidates old output.
cp results/pass2/pass2.obj results/undefined/pass2.obj
if ./build/pass2 results/undefined/pass1 results/undefined/pass2; then
    echo 'FAIL: undefined symbol accepted' >&2; exit 1
else
    status=$?
    test "$status" -eq 1
fi
diff -u tests/undefined.errors.expected results/undefined/pass2.errors.txt
test ! -s results/undefined/pass2.obj
if ./build/pass2 results/duplicate/pass1 results/duplicate/pass2; then
    echo 'FAIL: unsuccessful PASS 1 accepted' >&2; exit 1
else
    status=$?
    test "$status" -eq 1
fi
test ! -s results/duplicate/pass2.obj
echo 'PASS: forward/indexed reference, listing, H/T/E, reservation gap, 30-byte boundary, undefined symbol, PASS 1 rejection'
