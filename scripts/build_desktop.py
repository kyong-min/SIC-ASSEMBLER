#!/usr/bin/env python3
"""Build a self-contained macOS .app without touching coursework binaries."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent


def main():
    if sys.platform != 'darwin':
        raise SystemExit('이 빌드 스크립트는 macOS용입니다.')
    build = ROOT / 'build' / 'desktop'
    binaries = build / 'bin'
    binaries.mkdir(parents=True, exist_ok=True)
    groups = {
        'pass1': ['src/pass1/box_control.c', 'src/pass1/box_parse.c',
                  'src/pass1/box_locctr.c', 'src/pass1/box_symtab.c'],
        'pass2': ['src/pass2/box_control.c', 'src/pass2/box_encode.c', 'src/pass2/box_records.c'],
        'sic-emu': ['src/emulator/main.c', 'src/emulator/loader.c', 'src/emulator/cpu.c'],
        'sicxe': ['src/xe/main.c', 'src/xe/encode.c', 'src/xe/opcodes.c',
                  'src/pass1/box_parse.c', 'src/pass1/box_locctr.c', 'src/pass2/box_records.c'],
        'sicxe-emu': ['src/emulator-xe/main.c', 'src/emulator-xe/loader.c',
                      'src/emulator-xe/cpu.c'],
    }
    for name, sources in groups.items():
        subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Wpedantic', '-O2',
                        *sources, '-o', str(binaries / name)], cwd=ROOT, check=True)
    command = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean',
               '--windowed', '--name', 'SIC Assembler',
               '--osx-bundle-identifier', 'local.sic.assembler',
               '--distpath', str(ROOT / 'dist'), '--workpath', str(build / 'pyinstaller'),
               '--specpath', str(build), '--paths', str(ROOT / 'ui'),
               '--add-data', f'{ROOT / "ui/static"}:static',
               '--add-data', f'{ROOT / "samples"}:samples']
    for name in groups:
        command.extend(['--add-binary', f'{binaries / name}:build'])
    subprocess.run([*command, str(ROOT / 'ui/desktop.py')], cwd=ROOT, check=True)
    app = ROOT / 'dist' / 'SIC Assembler.app'
    # Desktop/Finder metadata can prevent the bundler's initial ad-hoc signature.
    subprocess.run(['xattr', '-cr', str(app)], check=True)
    subprocess.run(['codesign', '--force', '--deep', '--sign', '-', str(app)], check=True)
    subprocess.run(['xattr', '-cr', str(app)], check=True)
    subprocess.run(['codesign', '--verify', '--deep', '--strict', str(app)], check=True)
    print(f'앱 생성 완료: {ROOT / "dist/SIC Assembler.app"}')


if __name__ == '__main__':
    main()
