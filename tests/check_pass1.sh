#!/bin/sh
set -eu
mkdir -p results/small results/duplicate
./build/pass1 tests/small.asm results/small/pass1
diff -u tests/small.intermediate.expected results/small/pass1.intermediate.tsv
diff -u tests/small.symtab.expected results/small/pass1.symtab.tsv
diff -u tests/small.meta.expected results/small/pass1.meta.txt
test ! -s results/small/pass1.errors.txt
if ./build/pass1 tests/duplicate.asm results/duplicate/pass1; then
    echo 'FAIL: duplicate accepted' >&2; exit 1
else
    status=$?
    test "$status" -eq 1
fi
diff -u tests/duplicate.errors.expected results/duplicate/pass1.errors.txt
diff -u tests/duplicate.symtab.expected results/duplicate/pass1.symtab.tsv
echo 'PASS: line LOCCTR, SYMTAB, length, duplicate label'
