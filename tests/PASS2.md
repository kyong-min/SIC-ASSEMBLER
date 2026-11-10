# PASS 2 독립 기대값과 검증

수업 명세·지정 샘플은 미제공 상태다. 아래는 직접 작성한 샘플의 손계산이다.
기대 파일은 어셈블러 출력을 복사하거나 인코더를 호출해서 생성하지 않고 이 계산으로 고정했다.

## 주소 및 목적 코드

`pass2.asm`의 START=1000, 각 주소는 16진수다.

| 문장 | 주소 | 계산 | 기대 목적 코드 |
| --- | --- | --- | --- |
| FIRST LDA VALUE | 1000 | opcode 00, VALUE=1009 | 001009 |
| STA BUFFER,X | 1003 | opcode 0C, 1000+19=1013, x 비트: 1013 OR 8000=9013 | 0C9013 |
| JSUB ROUTINE | 1006 | opcode 48, ROUTINE=1017 | 481017 |
| VALUE WORD 5 | 1009 | 십진 5의 24비트 표현 | 000005 |
| NEG WORD -1 | 100C | 24비트 2의 보수 | FFFFFF |
| TEXT BYTE C'EOF' | 100F | ASCII E=45, O=4F, F=46 | 454F46 |
| HEX BYTE X'F1' | 1012 | 1바이트 상수 | F1 |
| BUFFER RESB 4 | 1013 | 1013~1016 예약 | 없음 |
| ROUTINE RSUB | 1017 | opcode 4C, 주소 필드 0000 | 4C0000 |
| END FIRST | 101A | FIRST=1000 | E의 주소 001000 |

길이: `101A - 1000 = 001A` (26바이트).
첫 Text 길이: 명령 9 + WORD 6 + 문자 3 + 16진 상수 1 = 19 (`13`)바이트.
예약 4바이트를 건너뛰고 1017에서 길이 3의 두 번째 Text를 시작한다.
H 이름은 `DEMO`에 공백 두 칸을 붙인다.
전체 H/T/E 및 줄별 리스팅 기대값은 `pass2.obj.expected`, `pass2.listing.expected`다.

## 추가 검증

- `longbyte.asm`: ASCII A~Z(26바이트) + 1~0(10바이트) = 36 (`24`)바이트.
  첫 T는 A~Z와 1234로 30 (`1E`)바이트, 두 번째 T는 주소 00001E에서
  567890(35 36 37 38 39 30) 6바이트다. `longbyte.obj.expected`와 전체 비교한다.
- `undefined.asm`: MISSING은 SYMTAB에 없으므로 줄 2 오류와 종료 코드 1을 기대한다.
  기존 정상 목적 파일을 같은 경로에 놓고 실행해 오류 시 비워지는 것도 확인한다.
- PASS 1의 중복 라벨 오류 산출물을 입력하면 PASS 2가 거부하고 빈 목적 파일을 남긴다.
- 기존 PASS 1 검증도 `make check`에서 함께 수행한다.

2026-11-09 호스트 macOS의 `make check` 통과. 컴파일 경고 없음.
결과 파일은 `results/pass2/`, `results/longbyte/`, `results/undefined/`에 보존했다.
Docker 데몬 소켓 접근 제한으로 Ubuntu 검증은 미완료이며 수업 지정 샘플 검증도 미완료다.
AddressSanitizer·UndefinedBehaviorSanitizer를 켠 빌드에서도 동일 검증을 통과했고 진단이 없었다.
