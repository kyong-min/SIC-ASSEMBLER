#!/bin/bash
# SIC/SIC-XE 어셈블러 빌드 및 샘플 실행 스크립트
# 사용법: bash build_and_run.sh
# 실행 환경: Linux (gcc/clang, C11 이상)

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SRC_DIR="$SCRIPT_DIR/../C소스코드"
OUT_DIR="$SCRIPT_DIR/../출력결과"
BUILD_DIR="$SCRIPT_DIR/build"
XE_SAMPLES_DIR="$SCRIPT_DIR/../../samples/xe"
SIC_SAMPLES_DIR="$SCRIPT_DIR/../../samples"

echo "=== SIC 어셈블러 빌드 ==="
mkdir -p "$BUILD_DIR"

cc -std=c11 -Wall -Wextra -Wpedantic -O2 \
    "$SRC_DIR/pass1/box_control.c" \
    "$SRC_DIR/pass1/box_parse.c" \
    "$SRC_DIR/pass1/box_locctr.c" \
    "$SRC_DIR/pass1/box_symtab.c" \
    -o "$BUILD_DIR/pass1"
echo "pass1 빌드 완료: $BUILD_DIR/pass1"

cc -std=c11 -Wall -Wextra -Wpedantic -O2 \
    "$SRC_DIR/pass2/box_control.c" \
    "$SRC_DIR/pass2/box_encode.c" \
    "$SRC_DIR/pass2/box_records.c" \
    -o "$BUILD_DIR/pass2"
echo "pass2 빌드 완료: $BUILD_DIR/pass2"

cc -std=c11 -Wall -Wextra -Wpedantic -O2 \
    "$SRC_DIR/pass1/box_control.c" \
    "$SRC_DIR/pass1/box_parse.c" \
    "$SRC_DIR/pass1/box_locctr.c" \
    "$SRC_DIR/pass1/box_symtab.c" \
    "$SRC_DIR/pass2/box_control.c" \
    "$SRC_DIR/pass2/box_encode.c" \
    "$SRC_DIR/pass2/box_records.c" \
    -o "$BUILD_DIR/sicxe"
echo "sicxe 빌드 완료: $BUILD_DIR/sicxe"

echo ""
echo "=== SIC 샘플 프로그램 실행 ==="

for prog in 01_basic 02_index 03_storage; do
    SAMPLE="$OUT_DIR/${prog}"
    ASM_SRC="$SIC_SAMPLES_DIR/${prog}.asm"

    if [ ! -f "$ASM_SRC" ]; then
        echo "소스 파일 없음: $ASM_SRC (출력결과 폴더의 기존 파일 사용)"
        continue
    fi

    echo ""
    echo "--- $prog PASS-1 ---"
    "$BUILD_DIR/pass1" "$ASM_SRC" "$SAMPLE/$prog"
    echo "PASS-1 완료 (종료코드: $?)"

    echo "--- $prog PASS-2 ---"
    "$BUILD_DIR/pass2" "$SAMPLE/$prog" "$SAMPLE/${prog}_out"
    echo "PASS-2 완료 (종료코드: $?)"
done

echo ""
echo "=== SIC/XE 샘플 프로그램 실행 ==="

XE_LIST="features xe_format2 xe_immediate xe_indexed xe_base xe_indirect xe_subroutine xe_shift"
for prog in $XE_LIST; do
    SAMPLE_DIR="$OUT_DIR/${prog}"
    ASM_SRC="$XE_SAMPLES_DIR/${prog}.asm"
    mkdir -p "$SAMPLE_DIR"

    if [ ! -f "$ASM_SRC" ]; then
        echo "소스 파일 없음: $ASM_SRC"
        continue
    fi

    echo ""
    echo "--- $prog ---"
    "$BUILD_DIR/sicxe" "$ASM_SRC" "$SAMPLE_DIR/${prog}_out"
    echo "완료 (종료코드: $?)"
done

echo ""
echo "=== 모든 샘플 실행 완료 ==="
echo "출력 결과 위치: $OUT_DIR"
