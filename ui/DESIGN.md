# 로컬 시연 앱 설계

2026-11-10 작성한 설계 기록이다. 아래의 추후 작업 중 Run 기반 UI는 구현되었으며
실제 실행 명령과 검증 상태는 [README.md](README.md)를 참고한다. Step은 후속 단계로 남긴다.

## 권장 최소 구조

브라우저의 HTML/CSS/JavaScript 한 화면과 Python 3 표준 라이브러리 HTTP 서버를
같은 Ubuntu 컨테이너에서 실행한다. 서버가 기존 C 실행 파일을 subprocess로 호출하고
파일과 stdout/stderr를 JSON으로 변환한다. 프런트엔드 빌드 도구나 별도 DB는 필요 없다.

흐름: 샘플 선택 → 소스 확인/편집 → SIC 또는 SIC/XE 어셈블 → 리스팅·심볼·목적 파일 확인 →
SIC 목적 파일 Run → 레지스터·메모리·장치 출력 확인.
SIC/XE는 어셈블 결과 확인까지 제공하고 실행 버튼을 비활성화한다.

```text
ui/
  DESIGN.md              현재 설계
  Dockerfile             추후: 기존 Ubuntu 이미지에 Python 3 추가
  server.py              추후: 정적 파일·JSON API·작업 관리
  cli_adapter.py         추후: CLI 실행 및 출력 파싱
  samples.json           추후: 모드별 샘플 ID·경로·메모리 표시 기본값
  static/
    index.html           추후: 한 화면
    app.js
    style.css
  tests/                 추후: CLI 변환·API·오류 흐름 검증
  runs/<job-id>/          추후: 원본·중간 파일·목적 파일·실행 결과
```

루트 Dockerfile과 제출 ZIP, 기존 src/·tests/·공식 로그 및 Ubuntu 결과를 유지한다.
UI 실행 산출물은 ui/runs/로 분리하고 추후 해당 디렉터리만 Git에서 제외한다.

## 실제 CLI와 파일 계약 확인

README, Makefile, 각 main/control 소스, check_samples/check_emulator/check_xe 테스트,
Ubuntu 실제 출력 파일을 대조했다. 현재 build/의 네 파일은 Linux ARM64 ELF다.
이번 설계 단계에서 macOS에서 실행하거나 기존 실행 파일을 재빌드하지 않았다.

| 기능 | 실제 명령 | 결과 |
| --- | --- | --- |
| SIC PASS 1 | `build/pass1 source.asm output-prefix` | prefix.parsed.tsv / intermediate.tsv / symtab.tsv / meta.txt / errors.txt |
| SIC PASS 2 | `build/pass2 pass1-prefix output-prefix` | prefix.listing.tsv / obj / errors.txt |
| SIC/XE | `build/sicxe source.asm output-prefix` | prefix.intermediate.tsv / symtab.tsv / meta.txt / listing.tsv / obj / errors.txt |
| SIC 실행 | `build/sic-emu object [step-limit [dump-start-hex dump-length-hex]]` | 성공 시 stdout에 레지스터 및 선택한 메모리 덤프 |

출력 prefix의 부모 폴더는 호출자가 먼저 만든다. 모든 CLI는 성공 0, 의미 오류 1,
사용법/파일 오류는 대체로 2를 반환한다. 진단은 errors.txt와 stderr 양쪽을 수집한다.
PASS 1 실패 시 PASS 2를 실행하지 않으며 오류가 있는 목적 파일은 실행하지 않는다.
성공 여부는 종료 코드, 산출 파일 존재 여부 및 정상 형식까지 확인한다.
SIC/XE에는 parsed.tsv가 없으므로 공통 화면에서 이를 필수 파일로 가정하지 않는다.

- SIC intermediate: 탭 구분 `줄 번호 / 주소 / 라벨 / 연산 / 피연산자`.
- SIC listing: 위 필드에 목적 코드 열을 추가한다. 빈 열·끝의 빈 목적 코드 열을 유지한다.
- SYMTAB: `심볼 / 주소`. meta: START, LENGTH는 16진수, ERRORS는 십진수.
- SIC 주소는 출력에서 보통 4자리, XE는 6자리다. UI 내부에서는 정수로 파싱하고 모드에 맞춰 표시한다.
- H/T/E는 `^` 구분, XE에는 M 레코드가 추가된다. 목적 파일 원문을 그대로 보여주고 다운로드한다.
- 원본의 공백/주석 줄은 listing에 없을 수 있으므로 원본 줄 번호를 기준으로 대응한다.
- 원본 편집기는 앞쪽 공백을 보존한다. 기존 파서는 첫 열의 토큰을 라벨로 취급한다.

실제 테스트 출력 예:

```text
A=000043 X=000003 L=FFFFFF PC=FFFFFF CC=0 STEPS=14
MEM[201B:0003]=414243
```

A/X/L/PC는 6자리 16진수, CC는 -1/0/1, STEPS는 십진수다.
실행 인자의 step-limit는 십진수(기본 100000), 메모리 시작/길이는 16진수다.
메모리 크기는 0x8000바이트이고 초기 L=FFFFFF를 최상위 RSUB 종료로 사용한다.
현재 CLI는 SW 전체 값을 출력하지 않으므로 UI에 SW 값을 임의로 만들어 표시하지 않는다.

## 화면 구성과 동작

한 화면을 소스·어셈블 결과·실행 결과 세 영역으로 구성한다.

1. 상단: SIC/SIC-XE 선택, 모드별 샘플 선택, 소스 편집, Assemble 버튼.
2. 어셈블 결과: PASS별 상태·오류, 리스팅 표, SYMTAB, 시작 주소/길이, 목적 파일 원문·다운로드.
3. 실행 결과: Run, 명령 수 한도, 선택적인 stdin, A/X/L/PC/CC/STEPS, 메모리 HEX/ASCII 표, 장치 출력.

첫 화면은 SIC와 01_basic을 선택한다. 02_index는 반복·인덱스 주소를,
03_storage는 BYTE·예약 영역을 시연한다. XE 선택 시 기본 예제는 samples/xe/features.asm이다.
다른 모드로 바꾸거나 소스를 수정하면 이전 결과는 과거 작업으로 보존하되
현재 소스에 대한 Run은 새 어셈블 성공 전까지 비활성화한다.
Run은 성공한 작업 ID의 .obj만 사용하며 UI가 임의 파일 경로를 전달하지 않는다.
XE에서는 “SIC/XE 어셈블만 지원, 실행기는 기본 SIC 전용”이라고 표시한다.

Run은 매번 목적 파일을 새로 로드해 초기 상태부터 실행한다. 버튼 문구도 이를 분명히 한다.
실행 중에는 Run을 잠그고, 오류나 한도 초과 시 진단을 표시한다.
현재 CLI는 오류 시 중간 레지스터·메모리를 출력하지 않으므로 이전 정상 상태를 현재 결과처럼 보이지 않는다.
기존 출력은 성공한 실행 ID와 함께 보존한다.

## 서버와 산출물 연결

| 제안 API | 입력 | 응답/역할 |
| --- | --- | --- |
| GET /api/samples?mode=sic 또는 sicxe | 모드 | 허용된 샘플 ID·원본·메모리 표시 기본값 |
| POST /api/assemble | mode, source | jobId, 소스 해시, 단계별 종료 코드·진단, listing, symbols, metadata, 목적 파일 |
| POST /api/run | jobId, stepLimit, stdin | runId, 실행 상태, 레지스터, 최종 메모리, 장치 출력·진단 |
| GET /api/jobs/{id}/artifacts/{kind} | 허용된 산출물 이름 | 원본 파일 다운로드 |

각 assemble 요청에 새 UUID 폴더를 만들고 source.asm, p1.*, p2.* 또는 xe.*를 저장한다.
실행은 하위 runs/<run-id>/에 stdout.bin, stderr.txt, result.json으로 보존한다.
어셈블 입력은 크기를 제한하고 CLI는 고정 실행 파일·인자 배열로 실행한다(shell=False).
경로는 서버가 정하고 jobId와 산출물 이름을 검증한다. 소스와 결과는 HTML이 아닌 텍스트로 렌더링한다.
시연용 서버는 같은 origin만 사용하고 호스트 포트는 127.0.0.1에만 공개한다.

예상 SIC 호출 순서(앱 구현 후 서버 내부):

```text
/app/build/pass1 /app/ui/runs/<job>/source.asm /app/ui/runs/<job>/p1
/app/build/pass2 /app/ui/runs/<job>/p1 /app/ui/runs/<job>/p2
/app/build/sic-emu /app/ui/runs/<job>/p2.obj 100000 0000 8000
```

마지막 명령은 최종 메모리 32KiB 전체를 한 번 받아 저장한다. 브라우저는 이를 16바이트씩
페이지로 표시하므로 메모리 표시 범위를 바꿀 때 프로그램을 다시 실행하지 않는다.
기본 선택 범위는 01_basic=100C:3, 02_index=201B:3, 03_storage=0:14다.
메모리의 바이트·ASCII와 별도로 필요한 경우 3바이트 WORD를 표시한다.

RD/WD 장치가 stdout을 공유한다는 점을 처리해야 한다.
실제 io 테스트는 `QA=000051 ...`처럼 장치 출력 Q와 상태 줄이 붙는다.
따라서 stdout을 바이트로 받고 끝의 상태+메모리 형식에 일치하는 고정 접미부를 파싱한다.
그 앞의 바이트는 장치 출력으로 별도 보존한다. UTF-8이 아닌 바이트도 HEX로 볼 수 있게 한다.
stdin은 요청에 포함한 바이트를 주고 EOF로 닫아 RD가 무기한 입력 대기하지 않도록 한다.
명령 한도 외에 서버의 실제 실행 시간 제한도 둔다. 시간 초과 프로세스는 종료하고 진단을 남긴다.

## 기존 Docker 환경에 붙이는 방법

루트 이미지를 기반으로 ui/Dockerfile을 추가하고 Python 3만 설치한다.
이미지 빌드 시 Makefile·src/를 /app에 복사해 `make CC=gcc bonus`로 C 실행 파일을 만든다.
샘플과 UI 코드도 이미지에 넣으며 서버는 컨테이너의 0.0.0.0:8000에서 실행한다.
호스트에서는 127.0.0.1:8000만 연결하고 ui/runs/를 bind mount해 결과를 보존한다.
기존 /workspace의 공식 build/·results/를 UI의 작업 공간으로 사용하지 않는다.

추후 구현 완료 시의 실행 형태(지금은 ui/Dockerfile과 server.py가 없으므로 실행 불가):

```sh
docker build --platform linux/arm64 -t sic-assembler:ubuntu24.04 .
docker build --platform linux/arm64 -f ui/Dockerfile -t sic-assembler-ui .
mkdir -p ui/runs
docker run --rm --platform linux/arm64 \
  -p 127.0.0.1:8000:8000 \
  --mount "type=bind,source=$(pwd)/ui/runs,target=/app/ui/runs" \
  sic-assembler-ui
```

브라우저 주소는 http://127.0.0.1:8000이다. 별도 컨테이너나 Docker 소켓 연결은 필요 없다.

## Step 지원과 변경 범위

| 기능 | 현재 상태 | 필요한 변경 |
| --- | --- | --- |
| SIC/SIC-XE 어셈블 화면 | CLI 사용 가능 | UI·서버·파일 어댑터만 추가 |
| SIC Run 및 최종 상태 | CLI 사용 가능 | UI·서버·stdout 변환만 추가, C 변경 없음 |
| SIC Step·Pause·실행 중 PC 표시 | 미지원 | CPU 한 명령 API, 상태 유지 프로세스, 통신 프로토콜·UI 추가 |
| SIC/XE 실행·Step | 미지원 | 별도 XE CPU·메모리·주소 지정·레지스터·M 처리 설계 필요, 첫 UI 범위에서 제외 |

현재 sic_run은 종료할 때까지 돌고 CLI 프로세스도 종료한다.
`step-limit=1`은 한 명령 뒤 계속 실행할 상황이면 오류로 끝나며 상태도 출력하지 않는다.
이를 Step으로 포장하거나 매번 처음부터 재실행해 단계 실행처럼 표시하지 않는다.

실제 Step을 추가할 후속 설계:

- cpu.c의 명령 하나 실행 부분을 sic_step으로 분리한다. 실행 가능/정상 종료/입력 대기/오류를 구분한다.
- 기존 sic_run은 sic_step 반복으로 유지해 기존 CLI와 회귀 테스트 계약을 보존한다.
- 별도 debug 실행 파일을 만들고 Machine 상태를 프로세스에 유지한다.
  load/step/run/reset/state/memory 요청에 JSON Lines로 응답한다.
- Run의 명령 예산은 요청마다 적용하고 누적 STEPS와 구분한다.
- RD/WD는 프로토콜의 stdin/stdout과 충돌하지 않도록 입력 버퍼·출력 이벤트로 분리한다.
- 각 상태에 PC·레지스터·메모리 변경분을 제공한다. 역방향 Step은 별도 기능으로 남긴다.
- Step으로 끝까지 실행한 결과와 기존 Run 결과가 같아야 한다. Step 뒤 Run, Reset,
  분기·JSUB/RSUB·I/O·오류 상태 및 한도 재개도 검증한다.

첫 버전의 Step 버튼은 숨기거나 “추후 지원”으로 비활성화한다.

## 구현 순서와 완료 기준(후속 단계)

1. 서버·정적 화면·샘플 선택과 모드 선택. Docker UI 이미지 및 결과 마운트 추가.
2. 어셈블 연결: SIC 두 PASS와 XE 경로 분리, 리스팅·오류·심볼·목적 파일 표시.
3. SIC Run 연결: 최종 상태·메모리·장치 출력 파싱, XE 실행 차단.
4. CLI 기대값과 UI 응답 비교 및 Docker 브라우저 시연. Step은 별도 요청 후 진행.

기본 3개는 samples/expected의 전체 산출물과 일치해야 한다.
SIC 실행은 A=7/RESULT=000007, X=3/OUT=414243, 저장 영역 보존을 기존 기대값과 비교한다.
XE는 features 목적 파일과 M 레코드를 기존 기대값과 비교하고 실행 요청을 거부한다.
중복 라벨·미정의 심볼·시간/명령 한도·장치 출력 Q의 접합·공백 TSV 열을 확인한다.
소스/모드 변경 후 과거 작업 실행 방지와 복수 요청의 폴더 분리도 확인한다.
C 변경 없이 시작하는 첫 버전에서도 기존 기본·가산점 테스트가 계속 통과해야 한다.
