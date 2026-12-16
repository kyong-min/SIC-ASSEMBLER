# SIC / SIC-XE Assembler & Emulator

A two-pass assembler and emulator for the SIC and SIC/XE architectures, written in C, with a desktop UI for macOS.

![SIC Assembler UI](docs/screenshot.png)

---

## Features

- **SIC mode** — full two-pass assembly (PASS 1 → PASS 2), H/T/E object records
- **SIC/XE mode** — Format 1/2/3/4, immediate `#`, indirect `@`, indexed `,X`, BASE-relative, PC-relative, M records
- **SIC emulator** — executes SIC object files; register/memory dump, trace output
- **SIC/XE emulator** — executes SIC/XE object files; supports all addressing modes, Format 2 register ops, BASE/PC/indexed addressing
- **8 built-in SIC samples** and **8 built-in SIC/XE samples** + 3 run samples
- Assembly listing, symbol table, and object code displayed side by side
- Step-by-step PASS 1 / PASS 2 animation

---

## Quick Start

[Watch the demo on Google Drive](https://drive.google.com/file/d/17ek1jTwrhrhOMHQUKrf2lgyaSHyIS0Gv/view?usp=sharing)

### macOS Desktop App

Open `dist/SIC Assembler.app` — no server or browser needed.

### Build from Source

```sh
make          # builds build/pass1 and build/pass2 (SIC)
make bonus    # also builds build/sic-emu, build/sicxe, build/sicxe-emu
```

**Run SIC assembler:**
```sh
./build/pass1 samples/01_basic.asm out/p1
./build/pass2 out/p1 out/p2
```

**Run SIC/XE assembler:**
```sh
./build/sicxe samples/xe/xe_indexed.asm out/xe
```

**Run SIC emulator:**
```sh
# 기본 실행
./build/sic-emu out/p2.obj

# step 제한 + 메모리 덤프 (start, length 모두 16진수)
./build/sic-emu out/p2.obj 1000 100C 3

# 트레이스 파일 추가
./build/sic-emu out/p2.obj 1000 100C 3 trace.json
```

**Run SIC/XE emulator:**
```sh
# 기본 실행
./build/sicxe-emu out/xe.obj

# step 제한 + 메모리 덤프
./build/sicxe-emu out/xe.obj 1000 001F 3

# 트레이스 파일 추가
./build/sicxe-emu out/xe.obj 1000 001F 3 trace.json
```

**CLI 형식 (두 에뮬레이터 공통):**
```
emulator object [step-limit [dump-start-hex dump-length-hex [trace-file]]]
```

**출력 예시 (SIC/XE):**
```
A=00003C X=000000 L=FFFFFF B=000000 S=000000 T=000000 PC=FFFFFF CC=0 STEPS=7
MEM[0015:0003]=00003C
```

**종합 예시 — 어셈블 후 바로 실행:**
```sh
./build/sicxe samples/xe/run/run_sum.asm out/run_sum
./build/sicxe-emu out/run_sum.obj 1000 0023 3
# → A=00003C X=000009 ... STEPS=18 / MEM[0023:0003]=00003C
```

### Web UI (Docker)

```sh
docker build -f ui/Dockerfile -t sic-assembler-ui .
docker run --rm -p 127.0.0.1:8000:8000 sic-assembler-ui
# open http://127.0.0.1:8000
```

---

## Project Structure

```
src/
  pass1/        box_parse.c · box_locctr.c · box_symtab.c · box_control.c
  pass2/        box_encode.c · box_records.c · box_control.c
  xe/           SIC/XE assembler (main.c · encode.c · opcodes.c)
  emulator/     SIC emulator   (main.c · loader.c · cpu.c)
  emulator-xe/  SIC/XE emulator (main.c · loader.c · cpu.c)
samples/
  *.asm         SIC samples
  xe/           SIC/XE samples (8개)
  xe/run/       실행용 SIC/XE samples (run_subroutine / run_sum / run_base)
tests/          check_pass1/2 · check_emulator · check_xe · check_emulator_xe
ui/             Python HTTP server + static frontend
dist/           macOS .app bundle
결과/            submission artifacts (report, source, execution logs)
```

---

## Output Files

| File | Description |
|---|---|
| `*.intermediate.tsv` | PASS 1 — address, label, operation, operand |
| `*.symtab.tsv` | Symbol table |
| `*.listing.tsv` | PASS 2 — listing with object code |
| `*.obj` | H/T/E object program |
| `*.errors.txt` | Errors (empty if none) |
