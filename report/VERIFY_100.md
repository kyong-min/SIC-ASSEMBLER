# 100회씩 검증 결과

- 실행: 2026-11-10T04:12:29.515954+00:00
- 환경: macOS-26.6.2-arm64-arm-64bit-Mach-O
- 범위: 실제 C CLI와 UI Python 어댑터. Docker·HTTP·브라우저 화면 검증은 아님.
- 기대값: 명시한 명령 주소·opcode 상수·산술 계산. 구현 출력에서 기대값을 만들지 않음.
- 에뮬레이터 입력: 어셈블러를 거치지 않고 독립 구성한 H/T/E. 정상 입력은 레지스터·메모리 32KiB 전체·장치 출력 비교.
- 예시 보존: ui/verification/assembler/*.asm 10개, emulator/*.obj 10개. 그룹마다 하나씩 선정.
- 나머지 입력·실행 파일·로그: 임시 디렉터리에서만 생성하고 실행 후 모두 삭제.
- 초기 실행에서 XE 기대값의 SUBR 오프셋을 21로 잘못 더한 것을 발견해 20(2+3+3+3+4+3+2)으로 수정하고 전체 재검증. C 구현 오류는 아님.
- 기존 C 코드, 루트 build/ 및 제출 ZIP은 변경하지 않음.

| 구분 | 정상 입력 | 예상 오류 | 통과 | 실패 |
| --- | ---: | ---: | ---: | ---: |
| assembler | 70 | 30 | 100 | 0 |
| emulator | 80 | 20 | 100 | 0 |

어셈블러는 기본 SIC 50건과 SIC/XE 50건을 합쳐 100건이다. 에뮬레이터 100건은 기본 SIC 전용이다.

## 검증 범주

- assembler: SIC forward/WORD boundaries — 10건
- assembler: SIC 26 opcodes/indexed/Text limit — 10건
- assembler: SIC BYTE/RESB/RESW/Text splitting — 10건
- assembler: SIC duplicate label — 10건
- assembler: SIC undefined symbol — 10건
- assembler: XE formats/addressing/M record — 10건
- assembler: XE base-relative boundaries — 10건
- assembler: XE PC-relative signed boundaries — 10건
- assembler: XE formats 1/2/register/shift/SVC — 10건
- assembler: XE operand/symbol/range errors — 10건
- emulator: ADD signed/24-bit wrap — 10건
- emulator: MUL/DIV/SUB signed truncation — 10건
- emulator: COMP/JEQ/JGT/JLT/J — 10건
- emulator: indexed character copy/TIX loop — 10건
- emulator: JSUB/RSUB/STL/LDL return linkage — 10건
- emulator: AND/OR/LDCH high-byte preservation/STCH — 10건
- emulator: register loads/stores/TIX/SW — 10건
- emulator: TD/RD/WD stdin/stdout prefix — 10건
- emulator: execution fault/limit — 10건
- emulator: malformed H/T/E loader rejection — 10건

개별 결과·입력 해시·기대/실제 레지스터: results/verify_100.json.
재실행: `python3 ui/verify_100.py` (Python 3, C 컴파일러, Make 필요).
