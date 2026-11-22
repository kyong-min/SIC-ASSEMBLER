# 기본 SIC 어셈블러

C 기반 기본 SIC 어셈블러 과제. 단계별 계획은 [PLAN.md](PLAN.md)를 참고한다.

## Ubuntu 개발 환경

Docker Desktop이 실행된 상태에서 프로젝트 루트에서 이미지를 빌드한다.
Ubuntu 24.04에 GCC, Make, util-linux(`script` 포함)를 설치한다.

```sh
docker build --platform linux/arm64 -t sic-assembler:ubuntu24.04 .
```

M4 Pro의 ARM64 환경에서 프로젝트 폴더를 `/workspace`에 마운트해 실행한다.
컨테이너의 `/workspace`에 저장한 파일은 호스트 프로젝트 폴더에 남는다.

```sh
docker run --rm -it --platform linux/arm64 \
  --mount "type=bind,source=$(pwd),target=/workspace" \
  sic-assembler:ubuntu24.04
```

컨테이너에서 환경을 확인한다.

```sh
uname -sm
gcc --version
make --version
script --version
```

호스트에서 한 번에 확인할 수도 있다.

```sh
docker run --rm --platform linux/arm64 \
  --mount "type=bind,source=$(pwd),target=/workspace" \
  sic-assembler:ubuntu24.04 \
  bash -c 'uname -sm && gcc --version && make --version && script --version'
```

과제 실행 로그는 컨테이너 안에서 실제 학번으로 파일명을 바꿔 기록한다.

```sh
mkdir -p logs
script logs/학번.txt
# 이후 빌드·실행·검증 명령 수행
exit
```

## 현재 검증 상태

2026-11-09: 사용자가 Ubuntu 24.04 ARM64에서 공식 검증을 실행했고 Codex가
`logs/202310241.txt`의 종료 코드 0과 실제 결과·SHA256을 확인했다. 기본 SIC 3개와
에뮬레이터·SIC/XE 검증 모두 통과했다. GCC 13.3.0, Make 4.3, script 2.39.3을 사용했다.

## PASS 1 (잠정 Box 구성)

수업 DFD가 아직 없어 아래는 기능에 따른 잠정 Box 구분이다.
수업 Box 번호·경계·파일 규격과의 일치 여부는 미확정이다.
각 Box는 공통 구조체를 통해 연결되며, 단계별 상태를 파일로 기록한다.
현재는 파일을 다시 읽어 Box를 각각 실행하는 방식이 아니다.

| C 소스 / 잠정 Box | 입력 | 출력 파일 (`<prefix>.` 뒤 이름) |
| --- | --- | --- |
| `src/pass1/box_parse.c` / 문장 분석 | 원본 ASM의 각 줄 | `parsed.tsv`: 줄 번호, 라벨, 연산, 피연산자 |
| `src/pass1/box_locctr.c` / 크기·주소 계산 | 분석 문장, 현재 LOCCTR | `intermediate.tsv`: 줄 번호, 문장 시작 LOCCTR, 라벨, 연산, 피연산자 |
| `src/pass1/box_symtab.c` / 심볼 등록 | 라벨, 문장 시작 LOCCTR | `symtab.tsv`: 심볼, 주소 (등록 순서) |
| `src/pass1/box_control.c` / 초기화·순회·종료 | 원본 경로, 출력 prefix, 각 Box 결과 | `meta.txt`: START·LENGTH·ERRORS, `errors.txt`: 줄별 오류; 모든 출력 파일 저장 제어 |

주소와 길이는 16진수, 줄 번호와 오류 수는 10진수다. 오류 발생 시 종료 코드는 1,
사용법·파일 오류는 2다. 오류가 있는 출력은 진단용이며 정상 PASS 2 입력으로 사용하지 않는다.
`START`의 프로그램 이름은 SYMTAB에 넣지 않는다. 중복 라벨은 최초 주소를 유지하고
해당 문장의 크기는 LOCCTR에 반영한다.

입력 규칙: 대문자 기본 SIC 26개 명령어(각 3바이트), `START`(16진 주소),
`END`, `WORD`(부호 있는 24비트 십진수), `RESW`·`RESB`(음이 아닌 십진수),
`BYTE C'...'`·`BYTE X'...'`를 지원한다. 라벨은 첫 열에서 시작하고,
라벨 없는 문장은 공백으로 시작한다. 라벨은 영문자로 시작하는 영숫자다.
공백 줄과 첫 비공백 문자가 `.`인 주석 줄은 무시한다. 인라인 주석은 지원하지 않는다.
문자 상수 길이는 바이트 수이며, SIC 주소 공간은 `0000`–`7FFF`다.
`END`는 필수이며 이후 문장은 오류다. 명령어 피연산자의 심볼 해석과 최종 검증은
후속 PASS 2 범위다. SIC/XE 명령어·지시어는 지원하지 않는다.

```sh
make
mkdir -p results/small
./build/pass1 tests/small.asm results/small/pass1
make check
```

`make CC=gcc`로 컴파일러를 지정할 수 있다. Docker 컨테이너에서도 같은 명령을 사용한다.
검증 입력은 직접 작성한 샘플이며 수업 지정 샘플이 아니다.
손계산과 검증 결과는 [tests/PASS1.md](tests/PASS1.md)에 기록했다.

## PASS 2 (잠정 기본 SIC 형식)

수업 명세·DFD가 현재 폴더에 없어 수업 규격과의 일치 여부는 미확정이다.
현재는 구분자 `^`를 쓰는 기본 SIC H/T/E 형식을 사용한다.
H는 이름 6칸(오른쪽 공백 패딩, 초과 시 앞 6자), 시작 주소 6자리,
프로그램 길이 6자리다. T는 시작 주소 6자리, 바이트 수 2자리,
연속 목적 코드이며 최대 30바이트다. 예약 영역에서 T를 종료한다.
E는 END 피연산자 심볼의 주소 6자리이며, 피연산자가 없으면 START 주소다.
주소·목적 코드는 대문자 16진수다. START가 없으면 프로그램 이름은 공백이다.

```sh
make
mkdir -p results/pass2
./build/pass1 tests/pass2.asm results/pass2/pass1
./build/pass2 results/pass2/pass1 results/pass2/pass2
make check
```

| C 소스 / 잠정 Box | 입력 | 출력 |
| --- | --- | --- |
| `src/pass2/box_control.c` / 읽기·리스팅·종료 | PASS 1의 `.meta.txt`, `.symtab.tsv`, `.intermediate.tsv` | `.listing.tsv`, `.errors.txt`; H/E 생성 및 `.obj` 저장 제어 |
| `src/pass2/box_encode.c` / 심볼 해석·목적 코드 | 중간 문장, 전체 SYMTAB | 문장별 바이트 → 리스팅·Text Box, 줄별 오류 → 오류 파일 |
| `src/pass2/box_records.c` / Text 구성 | 주소와 목적 코드 바이트, 예약 영역 경계 | 최대 30바이트 T 레코드 → `.obj` |

리스팅은 탭 구분 `줄 번호 / LOCCTR / 라벨 / 연산 / 피연산자 / 목적 코드`다.
공백·주석은 PASS 1 중간 파일에 없으므로 리스팅에도 포함하지 않는다.
명령어 주소는 심볼 및 `LABEL,X`를 지원하며 숫자 직접 주소는 지원하지 않는다.
`RSUB`에는 피연산자를 허용하지 않는다. PASS 1 오류가 있으면 실행을 거부한다.
PASS 2 오류 시 종료 코드 1과 진단 리스팅을 남기고 목적 파일은 비운다.
사용법·파일 접근 오류는 종료 코드 2다. 입력은 본 프로젝트 PASS 1의 정상 산출물을 전제로 한다.
손계산 기대값과 검증 근거는 [tests/PASS2.md](tests/PASS2.md)에 기록했다.

## SIC 에뮬레이터 및 별도 SIC/XE 모드

```sh
make bonus
make check-bonus
./build/sic-emu results/host-samples/02_index/pass2.obj 1000 201B 3
mkdir -p results/xe
./build/sicxe samples/xe/features.asm results/xe/features
```

`make`는 기본 SIC 두 PASS만 빌드하고 `make bonus`가 가산점 실행 파일을 추가한다.
에뮬레이터는 기본 SIC H/T/E만 읽는다. SIC/XE 목적 파일은 입력하지 않는다.
에뮬레이터 인자는 목적 파일, 최대 명령 수(기본 100000), 선택적인 메모리 시작 주소와
길이(16진수)다. A/X/L/PC/CC와 실행 횟수를 출력한다.
초기 L=FFFFFF를 최상위 RSUB 종료 약속으로 사용하며 예약 메모리는 0으로 초기화한다.
입출력 장치 00은 stdin, 01은 stdout이다. RD/WD는 해당 장치만 지원하고
TD는 두 장치를 준비 상태(CC=-1), 나머지는 비준비(CC=0)로 취급한다.
이는 동기식 가상 장치이며 실제 하드웨어의 비동기 I/O를 모델링하지 않는다.
SW 저장은 프로젝트 내 CC 표현(<:000040, =:000000, >:000080)을 사용한다.
잘못된 목적 레코드·주소·미지원 opcode·0 나눗셈·명령 한도 초과는 오류로 종료한다.

SIC/XE는 `build/sicxe 원본 출력-prefix`로 실행하는 독립된 두 PASS 어셈블러다.
형식 1/2/3/4, 즉시 `#`, 간접 `@`, 단순/인덱스 `,X`, `BASE`/`NOBASE`,
PC/base 상대 주소 및 형식 4의 M 레코드를 지원한다.
형식 3의 심볼은 PC 상대를 먼저 시도하고 base 상대를 시도한다.
둘 다 불가능하면 형식 4를 명시하도록 오류를 낸다.
형식 4의 상대 심볼(즉시 심볼 포함)에만 M 레코드(주소+1, 05 half-bytes)를 출력하며
숫자 즉시 상수에는 M을 출력하지 않는다. 단일 control section 용도다.
START는 16진수, 나머지 숫자 주소와 즉시 상수는 음이 아닌 십진수다.
WORD는 부호 있는 24비트 십진 정수다. EQU·ORG·LTORG·리터럴·표현식·외부 심볼·
프로그램 블록·복수 control section은 현재 범위에 포함하지 않는다.
XE 부동소수/특권 명령은 인코딩만 제공하며 XE 실행기는 구현하지 않았다.

## Ubuntu 공식 검증 로그

학번을 실제 숫자로 바꾸고 프로젝트 루트의 호스트 터미널에서 실행한다.
로그 파일이 있으면 덮어쓰지 않으므로 보존하거나 이름을 바꾼 뒤 재실행한다.

```sh
docker build --platform linux/arm64 -t sic-assembler:ubuntu24.04 .
docker run --rm -it --platform linux/arm64 \
  --mount "type=bind,source=$(pwd),target=/workspace" \
  sic-assembler:ubuntu24.04 sh scripts/record_ubuntu.sh 202310241
```

Ubuntu 24.04임을 검사하고 util-linux `script -e -f -c`로 `logs/학번.txt`에
환경·클린 빌드·입력·실행·기대값과 실제값·diff·회귀 결과를 기록한다.
모든 비교가 성공해야 `report/UBUNTU_RESULTS.md`가 생성된다.
최종보고서는 [report/FINAL_REPORT.md](report/FINAL_REPORT.md),
가산점 설계·손계산은 [tests/BONUS.md](tests/BONUS.md)를 참고한다.

검토용 압축과 Ubuntu 검증 후 최종 압축은 호스트의 Python 3로 생성한다.
압축에는 C 소스, 설정·빌드·실행 스크립트, 샘플·기대값·결과·보고서·로그·실행 파일과
SHA256 목록을 포함한다. DRAFT의 실행 파일은 호스트용임을 경로에 표시한다.

```sh
python3 scripts/package_submission.py --draft
# 학번 script 로그와 실제 Linux ARM64 ELF 실행 파일을 확보한 뒤:
python3 scripts/package_submission.py --student-id 202310241
```

최종 ZIP 생성 전 보고서의 미확정 학번·수업 자료·검증 상태를 실제 자료에 맞춰 갱신해야 한다.

학번은 `202310241`로 확정했다. 공식 로그는 `logs/202310241.txt`, 기본 SIC 결과는
`results/ubuntu-samples/`, 가산점 결과는 `results/ubuntu-emulator/`와
`results/ubuntu-xe/`에 저장한다. 마운트된 경로이므로 컨테이너 종료 후에도 남는다.
`results/ubuntu-inputs.sha256`와 `ubuntu-binaries.sha256`는 검증에 사용한 파일을 식별한다.
공식 로그와 실제 결과를 확인해 보고서와 최종 ZIP을 갱신했다.
최종 파일: `submission/sic-assembler_202310241.zip`. 실패 로그와 DRAFT ZIP은 제외한다.


최종 ZIP을 새 폴더에 푼 뒤 프로젝트 루트에서 재빌드한다.
배포 실행 파일은 Linux ARM64용이며 macOS에서는 재빌드가 필요하다.

```sh
make clean
make CC=gcc bonus
make CC=gcc check-bonus
sh scripts/check_samples.sh results/rebuild-samples
```

Ubuntu 검증에 사용한 C 소스·Makefile·Dockerfile 및 기대값은 변경하지 않았다.
수업 DFD의 Box 번호·경계·정확한 제출 형식 대조는 자료 미제공으로 미확정이다.

## 로컬 시연 앱 (ui/)

macOS에서는 `dist/SIC Assembler.app`을 더블클릭하면 전용 창으로 바로 열린다.
Docker, 별도 서버 실행, 브라우저 접속, 도메인이 필요 없다.
앱 생성 방법과 저장 위치는 [ui/README.md](ui/README.md)의 macOS 앱 실행 항목을 참고한다.
아래 Docker 명령은 웹 방식으로 실행할 때 사용한다.

어셈블러 탭에서 샘플 또는 `.asm` 파일을 SIC/SIC-XE로 변환하고 리스팅·목적 코드를 확인한다.
에뮬레이터 탭은 방금 생성한 기본 SIC 목적 파일을 Run해 실제 레지스터·메모리·오류를 표시한다.
SIC/XE 실행 및 Step은 지원하지 않는다. C 소스와 기존 제출 ZIP은 유지한다.

저장소 루트에서 실행:

```sh
docker build --platform linux/arm64 -f Dockerfile -t sic-assembler:ubuntu24.04 .
docker build --platform linux/arm64 -f ui/Dockerfile -t sic-assembler-ui .
mkdir -p ui/runs
docker run --rm --name sic-assembler-ui --platform linux/arm64 \
  -p 127.0.0.1:8000:8000 \
  --mount "type=bind,source=$(pwd)/ui/runs,target=/app/ui/runs" \
  sic-assembler-ui
```

접속 주소: **http://127.0.0.1:8000**. 출력 파일은 호스트 `ui/runs/`에 남는다.
자세한 시연·테스트 명령과 현재 미검증 항목은 [ui/README.md](ui/README.md)에 있다.
