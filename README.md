# SIC / SIC-XE Assembler

A two-pass assembler for the SIC and SIC/XE architectures, written in C, with a desktop UI for macOS.

![SIC Assembler UI](docs/screenshot.png)

---

## Features

- **SIC mode** — full two-pass assembly (PASS 1 → PASS 2), H/T/E object records
- **SIC/XE mode** — Format 1/2/3/4, immediate `#`, indirect `@`, indexed `,X`, BASE-relative, PC-relative, M records
- **8 built-in SIC samples** and **8 built-in SIC/XE samples**
- Assembly listing, symbol table, and object code displayed side by side
- Step-by-step PASS 1 / PASS 2 animation

---

## Quick Start

### macOS Desktop App

Open `dist/SIC Assembler.app` — no server or browser needed.

### Build from Source

```sh
make          # builds build/pass1 and build/pass2 (SIC)
make bonus    # also builds build/sicxe (SIC/XE)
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
  pass1/   box_parse.c · box_locctr.c · box_symtab.c · box_control.c
  pass2/   box_encode.c · box_records.c · box_control.c
samples/   SIC .asm samples
  xe/      SIC/XE .asm samples
ui/        Python HTTP server + static frontend
dist/      macOS .app bundle
결과/       submission artifacts (report, source, execution logs)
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
