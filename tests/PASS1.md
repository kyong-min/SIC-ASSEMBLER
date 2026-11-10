# PASS 1 손계산 및 검증

수업 DFD·지정 샘플은 미제공 상태다. `small.asm`은 검증용으로 직접 작성했다.
`*.expected` 파일은 다음 손계산 값을 고정한 비교 기준이다.

| 줄 | 문장 | 시작 LOCCTR | 크기(바이트) | 다음 LOCCTR |
| --- | --- | --- | --- | --- |
| 1 | COPY START 1000 | 1000 | 0 | 1000 |
| 2 | FIRST LDA ALPHA | 1000 | 3 | 1003 |
| 3 | STA BETA | 1003 | 3 | 1006 |
| 4 | ALPHA WORD 1 | 1006 | 3 | 1009 |
| 5 | CHARS BYTE C'EOF' | 1009 | 3 | 100C |
| 6 | HEX BYTE X'F1' | 100C | 1 | 100D |
| 7 | BETA RESW 1 | 100D | 3 | 1010 |
| 8 | BUF RESB 2 | 1010 | 2 | 1012 |
| 9 | RSUB | 1012 | 3 | 1015 |
| 10 | END FIRST | 1015 | 0 | 1015 |

주소는 16진수다. 길이는 `1015 - 1000 = 0015`(21바이트).
SYMTAB 기대값: FIRST=1000, ALPHA=1006, CHARS=1009, HEX=100C,
BETA=100D, BUF=1010. START의 COPY는 프로그램 이름이다.

`duplicate.asm`은 ALPHA를 1000과 1003에서 두 번 정의한다.
기대 결과는 종료 코드 1, `line 3: duplicate label`, SYMTAB의 ALPHA=1000 유지다.

2026-11-09 호스트 macOS에서 `make check` 통과:
컴파일 경고 없음, 줄별 LOCCTR·SYMTAB·프로그램 길이 기대 파일과 일치,
정상 입력 오류 파일 비어 있음, 중복 라벨 종료 코드·오류·최초 심볼 주소 일치.
실제 출력 파일은 `results/small/`과 `results/duplicate/`에 보존했다.
Ubuntu Docker 검증은 Docker 데몬 소켓 접근 제한으로 미완료다.
