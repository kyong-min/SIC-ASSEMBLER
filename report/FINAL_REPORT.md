# C 기반 기본 SIC 어셈블러 및 가산점 기능 보고서

작성일: 2026-11-09 / 학번: 202310241 / 제출 마감: 2026-11-30 23:59 Asia/Seoul.

Ubuntu 24.04 ARM64에서 클린 빌드 및 기본·가산점 검증을 완료했다.
공식 로그는 `../logs/202310241.txt`이며 2026-11-09 11:39:07~11:39:08 UTC에
실행되어 종료 코드 0으로 끝났다. 요약은 `UBUNTU_RESULTS.md`에 있다.
Codex가 로그와 실제 산출물, 독립 기대값, 입력 및 실행 파일 SHA256을 확인했다.
수업 배포 DFD·지정 예제·상세 제출 형식은 제공되지 않았다.
따라서 Box 분할과 파일 형식은 잠정이며 수업 규격 준수를 확정하지 않는다.

## 목표와 구현 범위

기본 SIC PASS 1에서 주소와 심볼을 결정하고 PASS 2에서 심볼을 해석하여
리스팅 및 H/T/E 목적 프로그램을 생성한다. 26개 기본 명령어와 START/END,
WORD/BYTE/RESW/RESB를 지원한다. 예약 영역은 목적 바이트를 생성하지 않는다.
명령어는 3바이트, 주소는 15비트, 정수는 24비트다.
입력 문법과 제한 사항은 README에 명시했다.

가산점은 기본 어셈블러와 별도 실행 파일로 추가했다.
SIC 에뮬레이터를 먼저 구현·검증한 뒤 SIC/XE 두 PASS 어셈블러를 추가했으며,
각 단계 뒤 기본 샘플 3개를 고정 기대값과 다시 비교했다.

## 환경과 재현 방법

호스트는 Apple Silicon macOS(Darwin arm64)이며 `/usr/bin/cc`와 Make로 검증했다.
Ubuntu 환경 정의는 Dockerfile의 Ubuntu 24.04 ARM64 + GCC/Make/util-linux/file이다.
Codex의 Docker 소켓 접근은 제한되어 사용자가 VS Code 터미널에서 제공된 명령을 실행했다.
Codex는 공유 폴더에 남은 공식 로그와 결과를 직접 읽어 검증했다. Ubuntu GCC 13.3.0,
GNU Make 4.3, util-linux script 2.39.3과 Linux aarch64를 확인했다.
첫 빌드의 stdio.h 누락은 Dockerfile에 build-essential을 설치하도록 수정해 해결했다.
호스트 환경 원문은 `../results/host-environment.txt`에 있다.

기본 빌드 `make`, 전체 가산점 빌드 `make bonus`, 전체 비교 `make check-bonus`.
공식 Ubuntu 기록은 실제 학번으로 `sh scripts/record_ubuntu.sh 학번`을 컨테이너 안에서 실행한다.
해당 스크립트는 `script -e -f -c`로 환경, 클린 빌드, 입력, 실행, 기대값과 실제값,
diff 및 단계별 회귀 검증을 `logs/학번.txt`에 기록한다. 명령 실패는 성공으로 숨기지 않는다.

## 실제 Codex 사용 방식

사용자가 단계별 범위를 지정했고 Codex가 폴더 자료 확인, 계획 작성, Docker/Make 설정,
C 코드·검증 스크립트·문서 작성, 터미널 실행과 결과 비교를 수행했다.
현재 폴더에 수업 자료가 없음을 확인해 Box나 지정 예제가 있다고 가정하지 않았다.
C 구현은 Codex가 작성했으며 실제 실행 검증도 Codex 도구로 수행했다.
사용자가 코드를 직접 작성하거나 별도로 검토했다고 주장하지 않는다.
사용자는 학번 202310241을 제공하고 Docker 빌드·검증 명령을 실제로 실행했다.
Codex는 전달된 성공 주장에만 의존하지 않고 script의 종료 기록, 실제 파일 비교,
86개 입력 파일과 4개 실행 파일의 기록된 SHA256을 확인했다.

주요 목적 코드·주소·레지스터·메모리 기대값은 명령표와 산술 계산에서 정했고,
어셈블러 출력으로 기대 파일을 덮어쓰는 방식은 사용하지 않았다.
이는 구현 출력에 독립적인 계산이지만, 별도 사람의 검토나 외부 어셈블러와의
교차 검증을 수행한 것은 아니다. Codex의 답변을 검증 없이 정답으로 취급하지 않고
고정 기대 파일과 diff, 오류 종료 코드, sanitizer를 통해 확인했다.
별도 하위 에이전트는 사용하지 않았다.

## DFD Box별 소스와 입출력 대응

실제 수업 DFD의 번호·경계는 미확정이다. 아래는 구현의 기능별 잠정 대응이다.
Box는 구조체/함수 호출로 연결하고 제어 Box에서 단계별 파일을 저장한다.
각 Box가 독립 실행 파일로 중간 파일을 다시 읽는 구조는 아니다.

| PASS / 잠정 Box | C 소스 | 입력 | 저장 출력 |
| --- | --- | --- | --- |
| 1 문장 분석 | src/pass1/box_parse.c | ASM 각 줄 | pass1.parsed.tsv |
| 1 LOCCTR | src/pass1/box_locctr.c | 문장·시작 주소·현재 LOCCTR | pass1.intermediate.tsv |
| 1 심볼 등록 | src/pass1/box_symtab.c | 라벨·주소 | pass1.symtab.tsv |
| 1 제어·종료 | src/pass1/box_control.c | ASM 경로·출력 prefix, 각 Box 결과 | pass1.meta.txt, pass1.errors.txt 및 위 파일 저장 |
| 2 읽기·리스팅·종료 | src/pass2/box_control.c | pass1.meta.txt / symtab.tsv / intermediate.tsv | pass2.listing.tsv, pass2.errors.txt, H/E 및 목적 파일 저장 |
| 2 심볼 해석·인코딩 | src/pass2/box_encode.c | 문장·SYMTAB | 목적 바이트 → 리스팅·Text Box, 오류 → errors.txt |
| 2 Text 구성 | src/pass2/box_records.c | 목적 바이트·주소·예약 경계 | pass2.obj의 T 레코드 |

공식 Ubuntu 파일은 `results/ubuntu-samples/샘플명/`에 보존했다.
이전 호스트 결과는 `results/host-samples/`로 구분한다.
START 이름은 SYMTAB에 넣지 않고 중복 라벨은 최초 주소를 유지한다.
PASS 1 오류가 있으면 PASS 2는 실행을 거부한다.
PASS 2 오류 시 목적 파일을 비워 과거 정상 출력이 남지 않도록 한다.

## 대체 SIC 샘플 3개: 독립 기대값과 실제 결과

지정 예제가 없어 사용자 지시에 따라 `samples/`에 직접 작성했다.
주소는 16진수다. 줄별 전체 기대 LOCCTR·SYMTAB·길이·리스팅·목적 파일은
`samples/expected/`에 고정해 두었다.

| 샘플 | 손계산 근거 | Ubuntu 실제 결과 |
| --- | --- | --- |
| 01_basic | START=1000, FIRST=1000, ALPHA=1009, RESULT=100C, END=100F. LDA=001009, STA=0C100C, RSUB=4C0000, WORD 7=000007. 길이 F, Text 길이 C | 전체 기대 파일 일치, 양 PASS 오류 없음 |
| 02_index | START=2000, LOOP=2003, ZERO=2012, COUNT=2015, DATA=2018, OUT=201B, END=201E. LDX=042012, LDCH=50A018, STCH=54A01B, TIX=2C2015, JLT=382003. 길이 1E, Text 길이 1B | 전체 기대 파일 일치, 양 PASS 오류 없음 |
| 03_storage | MSG=0, HEX=3, SPACE=4, NEG=8, GAP=B, TAIL=11, END=14. BYTE=454F46F1, WORD -1=FFFFFF, RSUB=4C0000. T 시작/길이=0/4,8/3,11/3. END TAIL → E=000011 | 전체 기대 파일 일치, 양 PASS 오류 없음 |

H 이름은 6칸, 시작 주소·프로그램 길이는 6자리다. T는 최대 30바이트이며
RESB/RESW마다 분리된다. E는 END의 심볼 주소다.
03_storage는 데이터가 아닌 실행 가능한 TAIL을 진입점으로 삼았다.

## 오류·경계 검증

`make check`에서 PASS 1 줄별 LOCCTR, SYMTAB와 프로그램 길이,
중복 라벨 오류와 최초 심볼 유지, 전방 참조, LABEL,X, 예약 영역 Text 분리,
30바이트 경계 및 긴 BYTE 분할, 미정의 심볼 오류와 빈 목적 파일,
오류가 있는 PASS 1 입력 거부를 확인했다. 근거는 tests/PASS1.md와 PASS2.md다.

## 에뮬레이터와 SIC/XE

`src/emulator/loader.c`, `cpu.c`, `main.c`는 H/T/E 로드, 기본 SIC 명령 실행,
최종 레지스터와 메모리 덤프를 담당한다.
초기 L=FFFFFF를 최상위 RSUB 종료 약속으로 사용한다.
01_basic은 A=7, RESULT=000007, 3 steps;
02_index는 A=43, X=3, CC=0, OUT=414243, 14 steps;
03_storage는 A=X=0, 1 step와 데이터·예약 메모리 보존을 기대했고 모두 일치했다.
추가 산술·부호 비교·분기·호출 복귀·논리 연산·stdin/stdout 장치 검증도 통과했다.

`src/xe/main.c`는 XE 전용 두 PASS 및 파일 입출력, `opcodes.c`는 형식/명령표,
`encode.c`는 형식 1~4 및 n/i/x/b/p/e를 담당한다.
형식 3은 PC 상대, 그다음 base 상대를 시도하며 범위를 벗어나면 형식 4를 요구한다.
형식 4의 상대 심볼은 5 half-byte M 레코드를 만든다.
손계산 예: +LDB #FAR=69102023, LDA FAR(BASE FAR)=034000,
LDA @PTR=02200F, LDCH TEXT,X=53A00F, +JSUB SUBRTN=4B102026.
PC +2047/-2048와 base 4095, 형식 1/2, 즉시 상수와 M 유무,
잘못된 addressing/shift/BASE/범위 오류를 검증했다.
가산점의 전체 독립 계산은 tests/BONUS.md에 있다.

기본 SIC 3개는 에뮬레이터 단계와 XE 단계 뒤에도 모두 기대값과 일치했다.
`-Wall -Wextra -Wpedantic -Werror` 및 AddressSanitizer/UndefinedBehaviorSanitizer
빌드에서도 전체 테스트가 통과했다(`results/bonus-sanitizer-check.txt`).

## 한계와 제출 상태

학번 및 Ubuntu 공식 검증은 완료했다. 수업 DFD·지정 예제·상세 출력 규격은
제공되지 않아 실제 수업 DFD의 Box 번호·경계 및 출력 규격 대조는 미완료로 남긴다.
최종 제출 파일은 `submission/sic-assembler_202310241.zip`이다.
이전 실패 로그와 DRAFT ZIP은 최종 ZIP에 포함하지 않는다.
최종 압축 도구는 학번 로그와 성공 표식, Ubuntu 결과, Linux ELF 실행 파일을 확인한 뒤
최종 ZIP 생성을 허용한다. 압축 내부에는 SHA256 파일 목록을 포함한다.

XE는 단일 control section을 대상으로 하며 EQU/ORG/리터럴/표현식/외부 심볼/
프로그램 블록/링커는 구현하지 않았다. XE 실행기는 없다.
에뮬레이터는 실제 비동기 장치·운영체제·인터럽트를 재현하지 않으며 SW의 CC 저장은
프로젝트 내부 규칙이다. 수업이 요구하는 추가 기능 여부는 명세 확보 후 판단해야 한다.

설계 참고: [SIC/SIC-XE 명령표(KKU)](https://gear.kku.ac.th/~watis/courses/188231/SIC_Inst_Table.pdf),
[SIC/SIC-XE 구조 강의 자료(NTHU)](https://www.cs.nthu.edu.tw/~chunfa/cs2422/slides/Week11a.pdf).

검토용 ZIP은 별도 임시 폴더에 풀어 SHA256 목록을 확인하고 새로 빌드한 뒤
`make check-bonus`를 실행해 전체 통과를 확인했다. 이는 호스트 macOS 검증이며
Ubuntu 검증과 구분한 사전 검증 기록이다. 최종 ZIP의 별도 해제·검증 결과는
`PACKAGE_VERIFICATION.md`와 `results/final-package-rebuild.txt`에 기록한다.


## 공식 Ubuntu 결과 확인

기본 SIC 3개 각각에 대해 parsed, intermediate, SYMTAB, 메타데이터, 리스팅,
목적 프로그램의 6개 파일(총 18개)을 고정 기대 파일과 바이트 단위로 비교했다.
각 샘플의 양 PASS 오류 파일 6개는 모두 비어 있다.
에뮬레이터의 basic/index/storage/ops/io 5개 결과는 기대값과 일치했다.
SIC/XE의 features/registers/pcplus/pcminus/basemax 5개 목적 파일과 정상 오류 파일,
range/invalid 2개 오류 진단·빈 목적 파일을 확인했다.
기본과 가산점 결과는 각각 `results/ubuntu-samples/`, `results/ubuntu-emulator/`,
`results/ubuntu-xe/`에 저장되어 있다. 단계별 기본 샘플 회귀 비교도 공식 로그에 있다.

`results/ubuntu-inputs.sha256`와 `ubuntu-binaries.sha256`의 모든 파일은
제출 문서·포장 도구를 갱신하기 전에 현재 파일과 일치함을 확인했다.
이후 포장 도구에서 실패 로그 제외만 추가했으며 C 소스·기대값·Makefile·Dockerfile은
검증된 버전을 유지했다. 실행 파일은 모두 Linux ARM64 ELF로 최종 ZIP에 포함한다.
