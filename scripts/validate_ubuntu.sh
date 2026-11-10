#!/bin/sh
set -eux
printf '\n=== ENVIRONMENT: Ubuntu 24.04 ARM64 ===\n'
uname -sm
cat /etc/os-release
. /etc/os-release
test "$ID" = ubuntu
test "$VERSION_ID" = 24.04
test "$(uname -s)" = Linux
test "$(uname -m)" = aarch64
gcc --version
make --version
script --version
date -u
mkdir -p report results
rm -f report/UBUNTU_RESULTS.md
printf '\n=== BASIC SIC: CLEAN BUILD AND REGRESSION ===\n'
make clean
make CC=gcc
file build/pass1 build/pass2
make CC=gcc check
printf '\n=== BASIC SIC: THREE SAMPLES, INPUTS, EXPECTED/ACTUAL, DIFF ===\n'
sh scripts/check_samples.sh results/ubuntu-samples
export SIC_SAMPLE_RESULTS=results/ubuntu-samples
export SIC_EMULATOR_RESULTS=results/ubuntu-emulator
export SIC_XE_RESULTS=results/ubuntu-xe
printf '\n=== BONUS: BUILD ===\n'
make CC=gcc bonus
printf '\n=== BONUS: SIC EMULATOR ===\n'
sh -x tests/check_emulator.sh
for name in basic index storage ops io; do
    cat "tests/emulator-$name.expected" "$SIC_EMULATOR_RESULTS/$name.txt"
done
printf '\n=== BASIC SIC: REGRESSION AFTER EMULATOR ===\n'
sh scripts/check_samples.sh results/ubuntu-samples
printf '\n=== BONUS: SIC/XE ASSEMBLER ===\n'
sh -x tests/check_xe.sh
cat tests/xe-features.obj.expected "$SIC_XE_RESULTS/features.obj"
printf '\n=== BASIC SIC: REGRESSION AFTER SIC/XE ===\n'
sh scripts/check_samples.sh results/ubuntu-samples
file build/sic-emu build/sicxe
# Preserve exact source/input/build versions used for this recorded run.
find src samples tests scripts -type f ! -path '*/__pycache__/*' -print | LC_ALL=C sort > results/ubuntu-input-files.txt
{
    sha256sum Dockerfile Makefile
    while IFS= read -r path; do sha256sum "$path"; done < results/ubuntu-input-files.txt
} > results/ubuntu-inputs.sha256
sha256sum build/pass1 build/pass2 build/sic-emu build/sicxe > results/ubuntu-binaries.sha256
{
    echo '# Ubuntu 검증 실행 결과'
    date -u
    uname -sm
    echo 'Ubuntu 24.04 ARM64 / GCC clean build'
    gcc --version
    echo '기본 SIC: results/ubuntu-samples/ — 3개 전체 PASS 1/2 기대값 일치'
    echo '가산점 에뮬레이터: results/ubuntu-emulator/ — PASS'
    echo '가산점 SIC/XE: results/ubuntu-xe/ — PASS'
    echo '각 가산점 단계 후 기본 SIC 샘플 3개 회귀 비교 — PASS'
} > report/UBUNTU_RESULTS.md
printf '%s\n' 'PASS: Ubuntu 24.04 clean build and all comparisons'
