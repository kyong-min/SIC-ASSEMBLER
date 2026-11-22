# SIC 어셈블러 UI

## macOS 앱 실행

`dist/SIC Assembler.app`을 Finder에서 더블클릭한다. 응용 프로그램 폴더로 옮겨도 된다.
전용 앱 창에서 실행되며 터미널, Docker, 브라우저 접속, 도메인이 필요 없다.
Python 런타임과 네이티브 C 실행 파일을 앱에 포함한다.
내부 로컬 서비스는 사용 가능한 임의 포트에서 자동 시작되고 앱을 닫으면 종료된다.
작업 결과는 `~/Library/Application Support/SIC Assembler/runs/`에 저장한다.
현재 빌드는 Apple Silicon Mac용이다.

개발자가 앱을 다시 빌드할 때만 Python 3와 Xcode Command Line Tools가 필요하다.
프로젝트 루트에서 실행한다.

```sh
python3 -m venv .venv-desktop
.venv-desktop/bin/python -m pip install -r ui/requirements-desktop.txt
.venv-desktop/bin/python scripts/build_desktop.py
```

앱용 C 바이너리는 `build/desktop/`에 따로 생성하며 기존 제출용 `build/` 실행 파일은 유지한다.
Apple 공증을 받지 않은 로컬 빌드이며 다른 Mac 배포용 서명·공증은 포함하지 않는다.

2026-11-15 macOS 검증: `.app` 빌드와 `codesign --verify --deep --strict` 통과.
실제 앱을 실행해 HTML/CSS/JavaScript와 샘플이 정상 로드됨을 확인했다.
실행 중인 앱 API에서 기본 SIC 샘플 3개 변환·실행, SIC/XE 샘플 변환에 성공했고
01_basic의 A=`000007`을 확인했다. 기존 통합 테스트도 HTTP 포함 9개 모두 통과했다.
파일 열기·저장 대화상자와 화면 배치의 수동 검수는 별도로 남아 있다.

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

처음 실행하면 `07_hello` 예시가 자동 변환된다. **에뮬레이터** 탭 → **Run**을 누른다. 다른 예시는 에뮬레이터 탭의 **실행 예시** 선택 → **예시 불러오기** → **Run**으로 실행한다.
실행 결과의 장치 출력에 `HELLO`가 보이면 성공이다. 각 샘플의 예상 결과는 두 탭의 안내에 표시된다.

추가 실행 예제:

| 샘플 | 실행 후 확인 |
| --- | --- |
| 04_arithmetic | (12+8−5)×3÷5 = 9, A=000009 |
| 05_loop_sum | 3을 5번 더해 15, A=00000F, X=000005 |
| 06_branch | 9>3이면 결과 1. LEFT를 2로 바꿔 변환·실행하면 0 |
| 07_hello | 장치 출력 HELLO |
| 08_echo | 기본 입력 A를 출력. 실행 설정에서 다른 영문자로 변경 가능 |

메모리 조회 주소는 샘플 선택 시 자동 설정된다. Run은 매번 처음부터 실행한다.
2026-11-15: 추가 예제의 레지스터·메모리·출력과 분기 변경 결과를 포함해 통합 테스트 10개 통과.

1. **어셈블러** 탭: SIC 선택 → `01_basic · 기본 명령·전방 참조` 선택 → **변환**.
   `.asm` 파일은 **ASM 파일 열기**로 불러온다(UTF-8, 최대 64 KiB).
   소스에서 라벨 없는 명령 앞의 공백을 유지한다.
2. 실제 리스팅과 목적 코드, START/LENGTH, 심볼, CLI 종료 코드를 확인한다.
   01_basic의 길이는 `000F`, LDA의 목적 코드는 `001009`이다.
   **파일 저장**로 현재 목적 파일을 받을 수 있다.
3. **에뮬레이터로 이동** → **Run**.
   성공한 기본 SIC 작업의 목적 파일이 자동 연결된다.
   A=`000007`, X=`000000`, L=PC=`FFFFFF`, CC=`0`, STEPS=`3`을 기대한다.
4. 메모리 주소 `100C`, 길이 `3` → **조회**.
   실제 바이트 `00 00 07`을 확인한다. 이 값은 `tests/emulator-basic.expected`의 값이다.
5. SIC/XE 모드 → `xe_features` → 변환하면 M 레코드를 포함하는 목적 코드가 표시된다.
   에뮬레이터 탭의 Run은 비활성화되며 **기본 SIC 전용** 안내가 표시된다.
6. `02_index`를 선택해 변환 후 **실행 설정**에서 명령 수 한도를 `1`로 바꾸고 Run하면 실제 `step limit exceeded`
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

## 어셈블러·에뮬레이터 각 100건 검증

```sh
python3 ui/verify_100.py
```

어셈블러는 SIC 50건·SIC/XE 50건, 에뮬레이터는 기본 SIC 100건이다.
정상 입력과 예상 오류 입력을 함께 검증한다. 실제 C CLI와 이 UI의 Python 어댑터를 호출하며
브라우저 화면 검증은 포함하지 않는다. 정상 에뮬레이터 입력은 어셈블러 출력에 의존하지 않고
별도로 구성한 H/T/E를 사용하며, 레지스터·32 KiB 전체 메모리·장치 출력을 비교한다.
기본 실행은 임시 폴더에서 C를 빌드하므로 기존 Linux build/를 변경하지 않는다.

예시는 `ui/verification/assembler/`의 .asm 10개와 `ui/verification/emulator/`의 .obj 10개만 남긴다.
나머지 예시·빌드·실행 산출물은 임시 폴더와 함께 삭제한다.
요약은 `report/VERIFY_100.md`, 개별 판정은 `results/verify_100.json`에 저장한다.

이미 빌드한 UI 이미지의 Ubuntu 실행 파일로 다시 검증하려면 저장소 루트에서 실행한다.

```sh
docker run --rm --platform linux/arm64 \
  --mount "type=bind,source=$(pwd),target=/project" \
  --workdir /project sic-assembler-ui \
  python3 ui/verify_100.py --bin-dir /app/build
```

## 실행 과정 애니메이션

에뮬레이터에서 Run을 누른 뒤 **재생** 또는 **한 단계씩**을 누르면 실제 실행 기록을
명령 읽기 → 입력 값 → 연산·판단 → 결과 반영 순서로 확인한다.
선택한 단계에 맞춰 레지스터·메모리·장치 출력이 바뀌며 변경된 레지스터가 강조된다.
속도 조절, 일시정지, 처음으로 돌아가기를 지원한다. `04_arithmetic`으로 계산 과정을 보기 좋다.
최초 2,000개 명령까지 재생하며 전체 Run의 명령 한도는 기존 설정을 따른다.
기존 CLI 출력은 유지하고, 선택적인 여섯 번째 인자로 JSONL 실행 기록 경로를 받는다.
