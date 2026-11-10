#!/usr/bin/env python3
"""Create a review archive, or a verified Ubuntu submission archive."""
import argparse
import hashlib
import platform
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser()
parser.add_argument('--draft', action='store_true', help='allow missing Ubuntu evidence; label ZIP DRAFT')
parser.add_argument('--student-id', default='')
args = parser.parse_args()
if args.student_id and (not args.student_id.isascii() or not args.student_id.isdigit()):
    parser.error('student ID must contain ASCII digits only')
executables = ['pass1', 'pass2', 'sic-emu', 'sicxe']
if not args.draft:
    if not args.student_id:
        parser.error('--student-id is required for a final archive')
    report = (ROOT / 'report/FINAL_REPORT.md').read_text()
    if '학번: 미확정' in report or '현재 압축 파일은 검토용 DRAFT' in report:
        parser.error('update the report with the actual student ID and completed verification before final packaging')
    log = ROOT / 'logs' / (args.student_id + '.txt')
    if not log.is_file():
        parser.error('official script log is missing')
    transcript = log.read_text(errors='replace')
    if ('PASS: Ubuntu 24.04 clean build and all comparisons' not in transcript
            or 'COMMAND_EXIT_CODE="0"' not in transcript):
        parser.error('official log does not show a successful complete Ubuntu run')
    if not (ROOT / 'report/UBUNTU_RESULTS.md').is_file():
        parser.error('Ubuntu verification receipt is missing')
    for name in executables:
        path = ROOT / 'build' / name
        data = path.read_bytes() if path.is_file() else b''
        if len(data) < 20 or data[:6] != b'\x7fELF\x02\x01' or int.from_bytes(data[18:20], 'little') != 183:
            parser.error(f'{name} must be a Linux ARM64 ELF executable')
    for name in ('01_basic', '02_index', '03_storage'):
        for suffix in ('parsed.tsv', 'intermediate.tsv', 'symtab.tsv', 'meta.txt', 'listing.tsv', 'obj'):
            prefix = 'pass2' if suffix in ('listing.tsv', 'obj') else 'pass1'
            expected = ROOT / 'samples/expected' / f'{name}.{suffix}'
            actual = ROOT / 'results/ubuntu-samples' / name / f'{prefix}.{suffix}'
            if not actual.is_file() or actual.read_bytes() != expected.read_bytes():
                parser.error(f'Ubuntu output does not match: {name}.{suffix}')
        for prefix in ('pass1', 'pass2'):
            error = ROOT / 'results/ubuntu-samples' / name / f'{prefix}.errors.txt'
            if not error.is_file() or error.stat().st_size:
                parser.error(f'Ubuntu error file is missing or nonempty: {error}')

files = {}
for name in ('Dockerfile', 'Makefile', 'README.md', 'PLAN.md', '.gitignore'):
    files[name] = (ROOT / name).read_bytes()
for directory in ('src', 'samples', 'tests', 'results', 'report', 'logs', 'scripts'):
    for path in sorted((ROOT / directory).rglob('*')):
        if path.is_symlink():
            parser.error(f'symlinks are not packaged: {path}')
        if path.match('*.failed-*.txt') or 'DRAFT' in path.name or path == ROOT / 'logs/STATUS.md':
            continue
        if path.is_file() and '__pycache__' not in path.parts:
            files[path.relative_to(ROOT).as_posix()] = path.read_bytes()
for name in executables:
    path = ROOT / 'build' / name
    if not path.is_file():
        parser.error(f'build executable missing: {name}; run make bonus first')
    destination = f'binaries/{platform.system().lower()}-{platform.machine()}/{name}' if args.draft else f'build/{name}'
    files[destination] = path.read_bytes()
if args.draft:
    status = ('DRAFT: Ubuntu official validation and student-ID script log are pending.\n'
              'Included host executables are for review; run make clean before rebuilding.\n'
              'This ZIP is not a completed LMS submission.\n')
    filename = 'sic-assembler_DRAFT.zip'
else:
    status = f'Ubuntu 24.04 ARM64 verified submission. Student ID: {args.student_id}\n'
    filename = f'sic-assembler_{args.student_id}.zip'
files['PACKAGE_STATUS.txt'] = status.encode()
manifest = ''.join(f'{hashlib.sha256(data).hexdigest()}  {name}\n' for name, data in sorted(files.items()))
files['MANIFEST.sha256'] = manifest.encode()
out = ROOT / 'submission' / filename
out.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as archive:
    for name, data in sorted(files.items()):
        info = zipfile.ZipInfo('sic-assembler/' + name)
        info.compress_type = zipfile.ZIP_DEFLATED
        mode = 0o755 if name.startswith(('build/', 'binaries/')) else 0o644
        info.external_attr = (0o100000 | mode) << 16
        archive.writestr(info, data)
with zipfile.ZipFile(out) as archive:
    bad = archive.testzip()
    if bad:
        raise SystemExit(f'ZIP integrity failure: {bad}')
digest = hashlib.sha256(out.read_bytes()).hexdigest()
out.with_suffix('.zip.sha256').write_text(f'{digest}  {out.name}\n')
print(out)
print(f'{len(files)} files; SHA256 {digest}')
