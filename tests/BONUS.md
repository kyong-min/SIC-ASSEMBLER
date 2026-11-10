# 가산점 설계와 독립 기대값

## 1. 기본 SIC 에뮬레이터

`src/emulator/loader.c`는 H/T/E 순서, 주소·길이·16진 데이터·겹침을 검증하고
32KiB 메모리에 적재한다. `cpu.c`는 3바이트 명령을 fetch/decode/execute하고,
`main.c`는 명령 한도와 최종 레지스터·메모리 출력을 제어한다.
24비트 정수는 덧셈·뺄셈·곱셈에서 하위 24비트를 유지하며 비교·나눗셈은 부호를 적용한다.
최상위 RSUB 종료를 위해 초기 L은 FFFFFF다. RD/WD/TD는 README의 가상 장치 규칙을 따른다.

손계산 기대값은 실행 결과를 읽기 전에 상수 파일로 작성했다.

| 기본 샘플 | 독립 실행 기대값 | 실제 호스트 결과 |
| --- | --- | --- |
| 01_basic | LDA 7 → STA RESULT → RSUB: A=7, RESULT=000007, 3 steps | 일치 |
| 02_index | X=0에서 문자 3개 복사, 각 반복 LDCH/STCH/TIX/JLT. 마지막 RSUB 포함 1+4×3+1=14 steps; A=43, X=3, CC=0, OUT=414243 | 일치 |
| 03_storage | END TAIL로 RSUB 한 번, A=X=0; 예약 영역은 0, WORD -1은 FFFFFF 유지 | 일치 |

03_storage는 기존 데이터 진입점 MSG 대신 TAIL을 진입점으로 정했다.
목적 데이터와 주소는 그대로이며 E 레코드만 000011이다.

추가 산술 샘플: -1+2=1, ×2=2, -2=0, ÷2=0, COMP -1은 >.
JGT와 JSUB/RSUB 뒤 저장한 L을 복구하고 LDCH 'A', AND FF, OR 2를 수행하면
A=43, X=0, L=FFFFFF, CC=1, 19 steps다.
SAVE=FFFFFF, RESULT=000000, STATUS=000080, XOUT=000000이다.
장치 샘플은 Q(51)를 stdin에서 읽어 stdout에 쓰고 A=51, CC=-1, 4 steps를 기대한다.
잘못된 T 길이와 명령 한도 초과도 오류로 검증한다.

## 2. SIC/XE 독립 모드

에뮬레이터의 검증이 통과한 뒤 구현했다.
기본 SIC의 PASS 1/2 실행 파일과 상태를 공유하지 않는다.
`src/xe/main.c`는 XE용 두 PASS 및 파일 제어, `opcodes.c`는 opcode/형식 표,
`encode.c`는 n/i/x/b/p/e 및 레지스터·주소 계산을 담당한다.
검증된 공통 문장 파서와 BYTE/WORD 검사, Text 레코드 조립 함수만 재사용한다.
출력은 `.intermediate.tsv`, `.symtab.tsv`, `.meta.txt`, `.listing.tsv`, `.errors.txt`, `.obj`다.

`features.asm` 손계산(주소 16진수):

| 주소 | 문장 | 독립 계산 | 목적 코드 |
| --- | --- | --- | --- |
| 1000 | CLEAR X | B4, X=1 | B410 |
| 1002 | LDA #5 | n=0,i=1, disp=5 | 010005 |
| 1005 | +LDB #FAR | opcode68+1, e=1, FAR=2023 | 69102023 |
| 1009 | LDA FAR / BASE FAR | n=i=1,b=1, disp=0 | 034000 |
| 100C | LDA @PTR | n=1,i=0,p=1, 101E−100F=F | 02200F |
| 100F | LDCH TEXT,X | n=i=x=p=1, 1021−1012=F | 53A00F |
| 1012 | ADDR A,X | 90, A=0,X=1 | 9001 |
| 1014 | SHIFTL X,16 | A4, X=1, 16−1=F | A41F |
| 1016 | FIX | format 1 | C4 |
| 1017 | +JSUB SUBRTN | 48+3, e=1, SUBRTN=2026 | 4B102026 |
| 101B | J FIRST | 1000−101E=−1E, 12bit FE2 | 3F2FE2 |
| 101E | PTR WORD 0 | 24bit 0 | 000000 |
| 1021 | TEXT BYTE C'AB' | ASCII | 4142 |
| 2023 | FAR WORD 7 | GAP 4096바이트 후 | 000007 |
| 2026 | SUBRTN RSUB | n=i=1, disp=0 | 4F0000 |

프로그램 길이=2029−1000=1029. 처음 30바이트 T 뒤 101E에서 5바이트 T,
예약 영역 뒤 2023에서 6바이트 T다.
상대 심볼을 가진 두 형식 4 명령에 대해 M^001006^05와 M^001018^05를 기대한다.
전체 정답은 `xe-features.obj.expected`에 고정했다.

경계 독립 계산: PC +2047 → disp=7FF → 0327FF,
PC −2048 → disp=800 → 032800,
BASE 0에서 FAR=FFF → disp=FFF → 034FFF.
`+LDA #1048575`는 011FFFFF이며 절대 상수이므로 M 레코드가 없다.
추가 형식 1/2·shift·SVC·레지스터 기대값은 `xe-registers.obj.expected`다.
범위 초과, #VALUE,X, +CLEAR, shift 17, 미정의 BASE는 오류여야 한다.

호스트 `make check-bonus`에서 위 비교와 각 단계 후 기본 SIC 3개 회귀 비교가 모두 통과했다.
Ubuntu 검증은 Docker 소켓 제한과 학번 미확정으로 아직 기록하지 못했다.

설계 참고 자료는 [Khon Kaen University SIC/SIC-XE 명령표](https://gear.kku.ac.th/~watis/courses/188231/SIC_Inst_Table.pdf)와
[National Tsing Hua University CS2422 강의 자료](https://www.cs.nthu.edu.tw/~chunfa/cs2422/slides/Week11a.pdf)다.
수업 배포 DFD·제출 명세를 대체하는 자료는 아니다.
