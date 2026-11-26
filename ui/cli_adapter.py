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
            ('03_storage', 'BYTE·예약 영역', 'samples/03_storage.asm', '0000', '30'),
            ('04_arithmetic', '사칙연산 → 9', 'samples/04_arithmetic.asm', '0021', '3'),
            ('05_loop_sum', '반복 덧셈 → 15', 'samples/05_loop_sum.asm', '001E', '3'),
            ('06_branch', '비교·조건 분기 → 1', 'samples/06_branch.asm', '0024', '3'),
            ('07_hello', '문자 출력 → HELLO', 'samples/07_hello.asm', '0019', '5'),
            ('08_echo', '키보드 입력 → 한 글자 출력', 'samples/08_echo.asm', '0014', '1')],
    'sicxe': [('xe_features',    'SIC/XE 형식·주소 지정 종합',    'samples/xe/features.asm',       '0000', '30'),
              ('xe_format2',    'Format 2 레지스터 연산',        'samples/xe/xe_format2.asm',     '0000', '30'),
              ('xe_immediate',  '즉시(#) 주소 지정',             'samples/xe/xe_immediate.asm',   '0000', '30'),
              ('xe_indexed',    '인덱스(,X)·TIXR 루프',         'samples/xe/xe_indexed.asm',     '0000', '30'),
              ('xe_base',       'BASE 상대 주소 지정',           'samples/xe/xe_base.asm',        '0000', '30'),
              ('xe_indirect',   '간접(@) 주소 지정',             'samples/xe/xe_indirect.asm',    '0000', '30'),
              ('xe_subroutine', 'JSUB·RSUB 서브루틴 호출',       'samples/xe/xe_subroutine.asm',  '0000', '30'),
              ('xe_shift',      'SHIFTL·SHIFTR 비트 시프트',     'samples/xe/xe_shift.asm',       '0000', '30')],
}
MEMORY_SIZE = 32768
SAMPLE_GUIDES = {
    '01_basic': '7을 읽어 RESULT에 저장합니다. A=000007, 메모리 100C에 00 00 07이 보이면 성공입니다.',
    '02_index': '인덱스 X로 ABC를 복사합니다. X=000003, 메모리 201B에 41 42 43 (ABC)이 보이면 성공입니다.',
    '03_storage': '문자·16진 상수와 예약 영역 예제입니다. 메모리 0000은 45 4F 46 F1로 시작하고 실행은 RSUB 한 번으로 끝납니다.',
    '04_arithmetic': '(12 + 8 − 5) × 3 ÷ 5를 계산합니다. A=000009, 메모리 0021에 00 00 09가 보이면 성공입니다.',
    '05_loop_sum': '3을 5번 더합니다. A=00000F (십진수 15), X=000005, 메모리 001E에 00 00 0F가 보이면 성공입니다.',
    '06_branch': '9와 3을 비교해서 큰 경우 1을 저장합니다. A=000001, 메모리 0024에 00 00 01이 보이면 성공입니다. LEFT를 2로 바꿔 다시 변환하면 결과는 0입니다.',
    '07_hello': '문자를 출력 장치에 하나씩 씁니다. 실행 결과의 장치 출력에 HELLO, HEX에 48 45 4C 4C 4F가 보이면 성공입니다.',
    '08_echo': '입력의 첫 바이트를 읽어 그대로 출력합니다. 기본 입력 A는 장치 출력 A, 메모리 0014의 41로 확인합니다. 실행 설정에서 다른 영문자로 바꿔 보세요.',
    'xe_features':  'SIC/XE 형식·주소 지정 종합 예제입니다. CLEAR·ADDR·SHIFTL 등 Format 2와 +JSUB(Format 4), BASE/NOBASE 지시어를 한 번에 확인합니다. 어셈블 전용입니다.',
    'xe_format2':  'Format 2 레지스터 연산 예제입니다. CLEAR로 초기화 후 ADDR·MULR·RMO로 A에 15(=5×3)가 저장됩니다. 리스팅에서 2바이트 명령어와 레지스터 코드를 확인하세요.',
    'xe_immediate': '즉시(#) 주소 지정 예제입니다. #0·#10·#20·#30을 순서대로 더해 60을 계산합니다. 목적 코드에서 ni 비트가 01(즉시)로 설정되는 것을 확인하세요.',
    'xe_indexed':  '인덱스(,X) 주소 지정과 TIXR 루프 예제입니다. DATA 배열(10·20·30)을 X 레지스터로 순회하며 합산합니다. TIXR T는 Format 2로 X를 증가시키고 T와 비교합니다.',
    'xe_base':       'BASE 상대 주소 지정 예제입니다. BUFF가 2048바이트 이상 떨어져 PC-relative 범위를 벗어나므로 +LDB(Format 4)로 B를 설정하고 BASE 지시어로 기준 주소를 지정합니다. M 레코드도 확인하세요.',
    'xe_indirect':   '간접(@) 주소 지정 예제입니다. #DATA로 DATA의 주소를 PTR에 저장한 뒤 @PTR로 PTR이 가리키는 값(42)을 읽습니다. 리스팅에서 ni 비트가 10(간접)으로 설정되는 것을 확인하세요.',
    'xe_subroutine': 'JSUB·RSUB 서브루틴 호출 예제입니다. +JSUB(Format 4)로 SQUARE를 호출해 5×5=25를 계산합니다. M 레코드에서 Format 4 주소 수정 항목을 확인하세요.',
    'xe_shift':      'SHIFTL·SHIFTR 비트 시프트 예제입니다. A=1을 왼쪽으로 3비트(×8→8), 오른쪽으로 1비트(÷2→4) 시프트합니다. Format 2 명령어로 2바이트 인코딩을 확인하세요.',
}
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
                 'memoryStart': start, 'memoryLength': length,
                 'guide': SAMPLE_GUIDES.get(key, ''), 'stdin': 'A' if key == '08_echo' else ''}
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
        pass1_steps = []
        for row in text(directory / artifacts['intermediate']).splitlines():
            fields = row.split('\t')
            if len(fields) >= 5:
                pass1_steps.append({'line': fields[0], 'address': fields[1], 'label': fields[2],
                                    'operation': fields[3], 'operand': fields[4]})
            elif len(fields) == 4:
                pass1_steps.append({'line': '', 'address': fields[0], 'label': fields[1],
                                    'operation': fields[2], 'operand': fields[3]})
        result = {'jobId': job_id, 'mode': mode, 'success': success, 'stages': stages,
                  'diagnostics': diagnostics, 'listing': listing, 'symbols': symbols, 'metadata': metadata,
                  'objectCode': object_code, 'pass1Steps': pass1_steps,
                  'sourceHash': hashlib.sha256(source.encode()).hexdigest(),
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
        stage = self.execute('sic-emu', [obj, str(step_limit), '0000', '8000', run_dir / 'trace.jsonl'], run_dir, stdin.encode('utf-8'))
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
        trace_rows = [json.loads(row) for row in text(run_dir / 'trace.jsonl').splitlines()]
        result['trace'] = trace_rows[1:] if trace_rows else []
        result['initialMemory'] = trace_rows[0]['initialMemory'] if trace_rows else None
        result['traceTruncated'] = bool(result['trace'] and result['registers'] and result['registers']['STEPS'] > len(result['trace']))
        (run_dir / 'result.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        return result
