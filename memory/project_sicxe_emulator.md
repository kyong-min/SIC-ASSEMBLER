---
name: SIC/XE 에뮬레이터 추가
description: build/sicxe-emu 구현 — XE CPU, 로더, 테스트 스크립트 추가 완료
type: project
---

SIC/XE 에뮬레이터(build/sicxe-emu)를 구현하여 check-bonus에 통합했다.

**Why:** SIC 어셈블러/에뮬레이터에 XE 모드 실행 검증 기능을 추가하기 위함.

**How to apply:** make check-bonus가 전부 PASS인 상태. 아래 설계 결정 참고.

## 주요 설계 결정
- 메모리 2^20 (1MB). `static XeMachine m`으로 BSS에 배치 (스택 overflow 방지).
- M 레코드: 형식 검증만, 재배치 없음 (절대 주소에 적재).
- FIX/FLOAT/NORM: no-op (F 레지스터 미지원이지만 features.asm 루프 테스트를 위해).
- HIO/SIO/TIO: "unsupported: privileged" 에러.
- SHIFTL: 24비트 순환 좌시프트, count = r2+1.
- SHIFTR: 24비트 산술 우시프트 (부호 유지), count = r2+1.
- SIC 호환 모드 (ni=00): bit15=x, 15비트 절대 주소.

## 새 파일
- src/emulator-xe/xesic.h, loader.c, cpu.c, main.c
- samples/xe/run/run_subroutine.asm, run_sum.asm, run_base.asm
- tests/check_emulator_xe.sh
- tests/emulator-xe-*.expected (8개)
