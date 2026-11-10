"""File-based adapter for the unchanged SIC command-line programs."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import uuid

ROOT = Path(__file__).resolve().parent.parent
SAMPLE_SPECS = {
    'sic': [('01_basic', '기본 명령·전방 참조', 'samples/01_basic.asm', '100C', '30'),
            ('02_index', '반복·인덱스 주소', 'samples/02_index.asm', '201B', '30'),
            ('03_storage', 'BYTE·예약 영역', 'samples/03_storage.asm', '0000', '30')],
    'sicxe': [('xe_features', 'SIC/XE 형식·주소 지정', 'samples/xe/features.asm', '0000', '30')],
}
MEMORY_SIZE = 32768
# A device can write arbitrary bytes, including a non-newline prefix, before this suffix.
STATE = re.compile(rb'A=([0-9A-F]{6}) X=([0-9A-F]{6}) L=([0-9A-F]{6}) PC=([0-9A-F]{6}) CC=(-?[01]) STEPS=([0-9]+)\nMEM\[0000:8000\]=([0-9A-F]{65536})\n\Z')


class RequestError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def text(path):
    return path.read_text(encoding='utf-8', errors='replace') if path.is_file() else ''


def parse_emulator(stdout):
    match = STATE.search(stdout)
    if not match:
        raise ValueError('에뮬레이터 출력 형식 오류')
    fields = match.groups()
    registers = dict(zip(('A', 'X', 'L', 'PC'), (v.decode('ascii') for v in fields[:4])))
    registers.update(CC=int(fields[4]), STEPS=int(fields[5]))
    device = stdout[:match.start()]
    return {'registers': registers, 'memoryHex': fields[6].decode('ascii'),
            'deviceOutput': device.decode('utf-8', errors='replace'), 'deviceHex': device.hex().upper()}


class Backend:
    def __init__(self, root=ROOT, binaries=None, runs=None, timeout=10):
        self.root = Path(root).resolve()
        self.binaries = Path(binaries or os.environ.get('SIC_BIN_DIR', self.root / 'build')).resolve()
        self.runs = Path(runs or os.environ.get('SIC_UI_RUNS', self.root / 'ui/runs')).resolve()
        self.runs.mkdir(parents=True, exist_ok=True)
        self.timeout = timeout

    def samples(self, mode):
        if not isinstance(mode, str) or mode not in SAMPLE_SPECS:
            raise RequestError('지원하지 않는 모드입니다.')
        return [{'id': key, 'title': title, 'source': text(self.root / path),
                 'memoryStart': start, 'memoryLength': length}
                for key, title, path, start, length in SAMPLE_SPECS[mode]]

    def execute(self, name, args, directory, stdin=b''):
        command = [str(self.binaries / name), *map(str, args)]
        try:
            result = subprocess.run(command, input=stdin, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, timeout=self.timeout,
                                    cwd=directory, check=False)
            code, stdout, stderr = result.returncode, result.stdout, result.stderr
        except subprocess.TimeoutExpired as exc:
            code, stdout = 124, exc.stdout or b''
            stderr = (exc.stderr or b'') + b'\nProcess time limit exceeded.'
        except OSError as exc:
            code, stdout = 127, b''
            stderr = f'CLI 실행 실패: {exc}. Ubuntu UI 이미지를 빌드해 실행하세요.'.encode()
        (directory / f'{name}.stdout.bin').write_bytes(stdout)
        (directory / f'{name}.stderr.txt').write_bytes(stderr)
        return {'program': name, 'exitCode': code, 'stdout': stdout.decode('utf-8', errors='replace'),
                'stderr': stderr.decode('utf-8', errors='replace')}

    def assemble(self, mode, source):
        if not isinstance(mode, str) or mode not in SAMPLE_SPECS or not isinstance(source, str):
            raise RequestError('모드와 소스를 확인하세요.')
        if not source.strip() or '\0' in source:
            raise RequestError('빈 소스 또는 NUL 문자는 사용할 수 없습니다.')
        if len(source.encode('utf-8')) > 65536:
            raise RequestError('소스는 64 KiB 이하여야 합니다.', 413)
        job_id = uuid.uuid4().hex
        directory = self.runs / job_id
        directory.mkdir()
        source_path = directory / 'source.asm'
        source_path.write_text(source, encoding='utf-8')
        stages = []
        if mode == 'sic':
            first = self.execute('pass1', [source_path, directory / 'p1'], directory)
            stages.append(first)
            if first['exitCode'] == 0:
                stages.append(self.execute('pass2', [directory / 'p1', directory / 'p2'], directory))
            prefix, pass1 = 'p2', 'p1'
        else:
            stages.append(self.execute('sicxe', [source_path, directory / 'xe'], directory))
            prefix = pass1 = 'xe'
        artifacts = {'source': 'source.asm', 'object': f'{prefix}.obj', 'listing': f'{prefix}.listing.tsv',
                     'symbols': f'{pass1}.symtab.tsv', 'metadata': f'{pass1}.meta.txt',
                     'intermediate': f'{pass1}.intermediate.tsv', 'errors': f'{prefix}.errors.txt',
                     'pass1Errors': f'{pass1}.errors.txt'}
        if mode == 'sic':
            artifacts['parsed'] = 'p1.parsed.tsv'
        success = all(stage['exitCode'] == 0 for stage in stages)
        diagnostics = []
        for name in dict.fromkeys((artifacts['pass1Errors'], artifacts['errors'])):
            if text(directory / name).strip():
                diagnostics.append(text(directory / name).strip())
        for stage in stages:
            if stage['stderr'].strip():
                diagnostics.append(stage['stderr'].strip())
        listing = []
        symbols = []
        metadata = {}
        try:
            for row in text(directory / artifacts['listing']).splitlines():
                fields = row.split('\t')
                if len(fields) != 6:
                    raise ValueError('잘못된 리스팅 열 수')
                listing.append(dict(zip(('line', 'address', 'label', 'operation', 'operand', 'objectCode'), fields)))
            for row in text(directory / artifacts['symbols']).splitlines():
                label, address = row.split('\t')
                symbols.append({'label': label, 'address': address})
            for row in text(directory / artifacts['metadata']).splitlines():
                key, value = row.split('=', 1)
                metadata[key] = value
            object_code = text(directory / artifacts['object'])
            if success and (diagnostics or not listing or metadata.get('ERRORS') != '0'
                            or not object_code.startswith('H^') or '\nE^' not in object_code):
                raise ValueError('필수 출력이 없거나 정상 형식이 아닙니다.')
        except ValueError as exc:
            success = False
            object_code = text(directory / artifacts['object'])
            diagnostics.append(f'출력 해석 오류: {exc}')
        result = {'jobId': job_id, 'mode': mode, 'success': success, 'stages': stages,
                  'diagnostics': diagnostics, 'listing': listing, 'symbols': symbols, 'metadata': metadata,
                  'objectCode': object_code, 'sourceHash': hashlib.sha256(source.encode()).hexdigest(),
                  'artifacts': {kind: filename for kind, filename in artifacts.items() if (directory / filename).is_file()},
                  'objectHash': hashlib.sha256(object_code.encode()).hexdigest() if success else None}
        (directory / 'job.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        return result

    def job(self, job_id):
        if not isinstance(job_id, str) or not re.fullmatch(r'[a-f0-9]{32}', job_id):
            raise RequestError('올바른 작업 ID가 아닙니다.', 404)
        directory = self.runs / job_id
        try:
            return directory, json.loads((directory / 'job.json').read_text(encoding='utf-8'))
        except (OSError, ValueError):
            raise RequestError('작업을 찾을 수 없습니다.', 404) from None

    def artifact(self, job_id, kind):
        directory, job = self.job(job_id)
        filename = job['artifacts'].get(kind)
        if not filename:
            raise RequestError('산출물을 찾을 수 없습니다.', 404)
        return directory / filename

    def run(self, job_id, step_limit=100000, stdin=''):
        directory, job = self.job(job_id)
        if not job['success']:
            raise RequestError('성공한 어셈블 결과가 필요합니다.', 409)
        if job['mode'] != 'sic':
            raise RequestError('SIC/XE는 어셈블만 지원합니다. 실행기는 기본 SIC 전용입니다.', 409)
        if isinstance(step_limit, bool) or not isinstance(step_limit, int) or not 1 <= step_limit <= 100000:
            raise RequestError('명령 한도는 1~100000 사이의 정수여야 합니다.')
        if not isinstance(stdin, str) or len(stdin.encode('utf-8')) > 8192:
            raise RequestError('입력은 UTF-8 텍스트 8 KiB 이하여야 합니다.')
        obj = self.artifact(job_id, 'object')
        if hashlib.sha256(obj.read_bytes()).hexdigest() != job['objectHash']:
            raise RequestError('목적 파일이 변경되었습니다. 다시 어셈블하세요.', 409)
        run_id = uuid.uuid4().hex
        run_dir = directory / 'runs' / run_id
        run_dir.mkdir(parents=True)
        stage = self.execute('sic-emu', [obj, str(step_limit), '0000', '8000'], run_dir, stdin.encode('utf-8'))
        result = {'jobId': job_id, 'runId': run_id, 'success': stage['exitCode'] == 0,
                  'exitCode': stage['exitCode'], 'diagnostics': stage['stderr'], 'registers': None, 'memoryHex': None,
                  'deviceOutput': '', 'deviceHex': ''}
        if not result['success']:
            device = (run_dir / 'sic-emu.stdout.bin').read_bytes()
            result.update(deviceOutput=device.decode('utf-8', errors='replace'), deviceHex=device.hex().upper())
        if result['success']:
            try:
                result.update(parse_emulator((run_dir / 'sic-emu.stdout.bin').read_bytes()))
            except ValueError:
                result.update(success=False, diagnostics='에뮬레이터 상태 출력 형식이 예상과 다릅니다. 원본 출력 파일을 확인하세요.')
        (run_dir / 'result.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        return result
