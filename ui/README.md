# SIC Lab 로컬 시연 앱

Python 3 표준 라이브러리 서버와 HTML/JavaScript 두 탭 화면이다.
기존 C CLI를 별도 프로세스로 호출하며 기존 C 소스와 제출 ZIP은 수정하지 않는다.

## Docker 실행

저장소 루트의 터미널에서 순서대로 실행한다. Docker Desktop이 실행되어 있어야 한다.

```sh
docker build --platform linux/arm64 -f Dockerfile -t sic-assembler:ubuntu24.04 .
docker build --platform linux/arm64 -f ui/Dockerfile -t sic-assembler-ui .
mkdir -p ui/runs
docker run --rm --name sic-assembler-ui --platform linux/arm64 \
  -p 127.0.0.1:8000:8000 \
  --mount "type=bind,source=$(pwd)/ui/runs,target=/app/ui/runs" \
  sic-assembler-ui
```

접속: **http://127.0.0.1:8000**. 종료는 컨테이너 실행 터미널에서 Ctrl+C.
포트가 사용 중이면 `-p 127.0.0.1:8001:8000`으로 바꾸고 http://127.0.0.1:8001 에 접속한다.
이미지 안의 `/app/build/`에서 C 실행 파일을 새로 빌드한다.
호스트의 기존 build/·results/·공식 로그·제출 ZIP을 덮어쓰지 않는다.
루트 이미지에 Python 3만 추가하며 pip나 npm 설치는 필요 없다.

## 시연 순서

1. **어셈블러** 탭: SIC 선택 → `01_basic · 기본 명령·전방 참조` 선택 → **변환**.
   `.asm` 파일은 **ASM 파일 열기**로 불러온다(UTF-8, 최대 64 KiB).
   소스에서 라벨 없는 명령 앞의 공백을 유지한다.
2. 실제 리스팅과 목적 코드, START/LENGTH, 심볼, CLI 종료 코드를 확인한다.
   01_basic의 길이는 `000F`, LDA의 목적 코드는 `001009`이다.
   **다운로드**로 현재 목적 파일을 받을 수 있다.
3. **에뮬레이터로 가져오기** → **Run**.
   성공한 기본 SIC 작업의 목적 파일이 자동 연결된다.
   A=`000007`, X=`000000`, L=PC=`FFFFFF`, CC=`0`, STEPS=`3`을 기대한다.
4. 메모리 시작 주소 `100C`, 표시 길이 `3` → **범위 보기**.
   실제 바이트 `00 00 07`을 확인한다. 이 값은 `tests/emulator-basic.expected`의 값이다.
5. SIC/XE 모드 → `xe_features` → 변환하면 M 레코드를 포함하는 목적 코드가 표시된다.
   에뮬레이터 탭의 Run은 비활성화되며 **기본 SIC 전용** 안내가 표시된다.
6. `02_index`를 선택해 변환 후 명령 한도를 `1`로 Run하면 실제 `step limit exceeded`
   오류가 표시된다. 한도를 `100000`으로 돌려 Run하면 X=`000003`, OUT(201B)=`41 42 43`이다.

소스 또는 모드를 변경하면 기존 목적 파일과 실행 결과의 연결을 해제한다.
현재 소스를 다시 변환해야 실행할 수 있다. 요청 중 소스를 변경해도 이전 응답을
현재 결과로 적용하지 않는다. Run은 매번 처음부터 실행하며 Step은 제공하지 않는다.
SIC/XE는 어셈블만 지원하고 실행 요청은 서버에서도 거부한다.
기존 에뮬레이터가 실패하면 중간 레지스터·메모리는 출력하지 않으므로 UI도 표시하지 않는다.

## 산출물과 실행 제한

`ui/runs/<작업 ID>/`에 source.asm, p1.*·p2.* 또는 xe.*, job.json 및 CLI 진단을 저장한다.
실행별 stdout.bin, stderr.txt, result.json은 해당 작업의 `runs/<실행 ID>/`에 저장한다.
컨테이너를 종료해도 bind mount한 호스트 폴더에 남는다. 정리는 앱 종료 후 직접 한다.
장치 출력과 상태 줄이 붙는 CLI 형식도 처리하며 장치 원문과 HEX를 별도로 표시한다.
메모리는 실행 종료 시 32 KiB 전체를 가져오고, 화면에서는 최대 0x100바이트씩 조회한다.
표시 범위 변경은 재실행하지 않는다. 입력 장치 00=stdin, 출력 장치 01=stdout이다.
stdin 텍스트는 UTF-8 최대 8 KiB로 전달하고 EOF로 닫는다.
명령 한도는 1~100000, CLI 실제 실행 시간 제한은 10초다.

## 검증 명령

Docker UI 이미지 안에서 CLI·HTTP 통합 테스트를 실행한다. 기존 제출 산출물을 사용하거나 수정하지 않고
임시 디렉터리에 같은 C 소스를 새로 빌드한다.

```sh
docker run --rm --platform linux/arm64 sic-assembler-ui \
  python3 -m unittest discover -s ui/tests -v
```

앱 실행 중 다른 터미널에서 HTTP 연결도 확인할 수 있다.

```sh
curl --fail http://127.0.0.1:8000/api/health
```

호스트 개발용(네이티브 C 컴파일러·Make·Python 3가 있는 환경):

```sh
python3 -m unittest discover -s ui/tests -v
```

이미지 밖에서 서버를 띄우려면 `SIC_BIN_DIR`에 해당 OS용으로 따로 빌드한 실행 파일 디렉터리를
지정한다. 현재 루트 build/는 Linux ARM64용이므로 macOS에서 직접 실행할 수 없다.
서버 기본 바인딩은 127.0.0.1이고 Docker에서는 0.0.0.0으로 설정한다.
이 앱은 로컬 시연용이며 인터넷에 공개하는 호스팅을 전제로 하지 않는다.

## 이번 환경의 검증 결과

2026-11-10, macOS에서 변경하지 않은 C 소스를 임시 폴더에 빌드해 테스트했다.
9개 테스트 중 7개 통과, HTTP 테스트 2개는 포트 바인딩 제한으로 skip했다.
기본 SIC 3개에 대해 parsed/intermediate/SYMTAB/meta/listing/object 전체 기대값과
에뮬레이터 레지스터·메모리를 비교했다. XE의 목적 파일과 실행 거부, 중복 라벨·미정의 심볼,
명령 한도·프로세스 시간 제한·장치 출력 접합 처리도 확인했다.
JavaScript 구문 검사도 통과했다.

**미검증:** Docker 이미지 빌드/기동, HTTP 연결, 브라우저에서 실제 변환→Run 흐름과 시각적 레이아웃.
Docker 소켓 접근과 호스트 포트 바인딩이 제한되었고 연결된 브라우저가 없어 실행하지 못했다.
위 Docker 명령과 시연 순서로 확인해야 한다. HTTP/API 테스트 통과를 브라우저 검증으로 간주하지 않는다.
