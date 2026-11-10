#!/bin/sh
set -eux
output=${1:-results/host-samples}
mkdir -p "$output"
for name in 01_basic 02_index 03_storage; do
    mkdir -p "$output/$name"
    cat "samples/$name.asm"
    ./build/pass1 "samples/$name.asm" "$output/$name/pass1"
    ./build/pass2 "$output/$name/pass1" "$output/$name/pass2"
    for suffix in parsed.tsv intermediate.tsv symtab.tsv meta.txt; do
        cat "samples/expected/$name.$suffix" "$output/$name/pass1.$suffix"
        diff -u "samples/expected/$name.$suffix" "$output/$name/pass1.$suffix"
    done
    for suffix in listing.tsv obj; do
        cat "samples/expected/$name.$suffix" "$output/$name/pass2.$suffix"
        diff -u "samples/expected/$name.$suffix" "$output/$name/pass2.$suffix"
    done
    test ! -s "$output/$name/pass1.errors.txt"
    test ! -s "$output/$name/pass2.errors.txt"
    echo "PASS: $name (LOCCTR, SYMTAB, length, listing, H/T/E)"
done
