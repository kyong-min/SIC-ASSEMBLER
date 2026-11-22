"""Real CLI integration tests; build into a temporary copy, never root build/."""
from http.client import HTTPConnection
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'ui'))
from cli_adapter import Backend, RequestError
from server import make_server


class AppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='sic-ui-tests-')
        cls.work = Path(cls.temp.name)
        cls.native = cls.work / 'native'
        cls.native.mkdir()
        shutil.copy2(ROOT / 'Makefile', cls.native)
        shutil.copytree(ROOT / 'src', cls.native / 'src')
        build = subprocess.run(['make', 'CC=cc', 'bonus'], cwd=cls.native,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if build.returncode:
            raise RuntimeError(build.stdout)
        cls.backend = Backend(ROOT, cls.native / 'build', cls.work / 'runs')
        try:
            cls.http_server = make_server('127.0.0.1', 0, cls.backend)
        except PermissionError:
            cls.http_server = None
        if cls.http_server is not None:
            cls.thread = threading.Thread(target=cls.http_server.serve_forever, daemon=True)
            cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        if cls.http_server is not None:
            cls.http_server.shutdown()
            cls.http_server.server_close()
            cls.thread.join()
        cls.temp.cleanup()

    def sample(self, name, mode='sic'):
        return next(s for s in self.backend.samples(mode) if s['id'] == name)

    def test_10_interactive_samples_expected_results(self):
        cases = [
            ('04_arithmetic', '000009', '000000', '0021', '000009', ''),
            ('05_loop_sum', '00000F', '000005', '001E', '00000F', ''),
            ('06_branch', '000001', '000000', '0024', '000001', ''),
            ('07_hello', '00004F', '000005', '0019', '48454C4C4F', 'HELLO'),
            ('08_echo', '000041', '000000', '0014', '41', 'A'),
        ]
        for name, a, x, address, memory, output in cases:
            with self.subTest(sample=name):
                sample = self.sample(name)
                self.assertTrue(sample['guide'])
                job = self.backend.assemble('sic', sample['source'])
                self.assertTrue(job['success'], job)
                result = self.backend.run(job['jobId'], 100000, sample['stdin'])
                self.assertTrue(result['success'], result)
                self.assertEqual(result['registers']['A'], a)
                self.assertEqual(result['registers']['X'], x)
                start = int(address, 16) * 2
                self.assertEqual(result['memoryHex'][start:start + len(memory)], memory)
                self.assertEqual(result['deviceOutput'], output)
        source = self.sample('06_branch')['source'].replace('LEFT WORD 9', 'LEFT WORD 2')
        job = self.backend.assemble('sic', source)
        self.assertTrue(job['success'], job)
        self.assertEqual(self.backend.run(job['jobId'])['registers']['A'], '000000')

    def test_11_trace_replays_real_execution(self):
        for name in ('04_arithmetic', '05_loop_sum', '06_branch', '07_hello', '08_echo'):
            with self.subTest(sample=name):
                sample = self.sample(name)
                job = self.backend.assemble('sic', sample['source'])
                result = self.backend.run(job['jobId'], stdin=sample['stdin'])
                memory = bytearray.fromhex(result['initialMemory'])
                previous = None
                output = bytearray()
                for step in result['trace']:
                    if previous is not None:
                        self.assertEqual(step['before'], previous)
                    self.assertEqual(memory[step['pc']], step['opcode'])
                    if step['opcode'] == 0xDC:
                        output.append(step['before'][0] & 255)
                    for address, value in step['changes']:
                        memory[address] = value
                    previous = step['after']
                self.assertEqual(memory.hex().upper(), result['memoryHex'])
                self.assertEqual(output.hex().upper(), result['deviceHex'])
                self.assertEqual(len(result['trace']), result['registers']['STEPS'])
                self.assertEqual(previous[:4], [int(result['registers'][k], 16) for k in ('A', 'X', 'L', 'PC')])
                self.assertFalse(result['traceTruncated'])
                if name == '04_arithmetic':
                    add = next(step for step in result['trace'] if step['opcode'] == 0x18)
                    self.assertEqual((add['before'][0], add['after'][0]), (12, 20))

    def request(self, path, body=None, headers=None):
        if self.http_server is None:
            self.skipTest('HTTP port binding is restricted in this environment')
        client = HTTPConnection('127.0.0.1', self.http_server.server_port, timeout=15)
        client.request('GET' if body is None else 'POST', path,
                       None if body is None else json.dumps(body),
                       headers or ({'Content-Type': 'application/json'} if body is not None else {}))
        response = client.getresponse()
        status, data, mime = response.status, response.read(), response.getheader('Content-Type')
        client.close()
        return status, json.loads(data) if 'application/json' in mime else data

    def test_01_http_basic_flow_and_actual_expectations(self):
        # This is HTTP/CLI verification, not a browser automation claim.
        status, page = self.request('/')
        self.assertEqual(status, 200)
        self.assertIn('어셈블러'.encode(), page)
        self.assertIn('에뮬레이터'.encode(), page)
        status, samples = self.request('/api/samples?mode=sic')
        self.assertEqual(status, 200)
        first = next(s for s in samples['samples'] if s['id'] == '01_basic')
        status, job = self.request('/api/assemble', {'mode': 'sic', 'source': first['source']})
        self.assertTrue(job['success'])
        self.assertEqual([stage['program'] for stage in job['stages']], ['pass1', 'pass2'])
        self.assertEqual(job['objectCode'], (ROOT / 'samples/expected/01_basic.obj').read_text())
        status, obj = self.request(f"/api/jobs/{job['jobId']}/artifacts/object")
        self.assertEqual(obj.decode(), job['objectCode'])
        status, result = self.request('/api/run', {'jobId': job['jobId'], 'stepLimit': 1000})
        self.assertEqual(status, 200)
        self.assertTrue(result['success'])
        self.assertEqual(result['registers'], {'A': '000007', 'X': '000000', 'L': 'FFFFFF',
                                              'PC': 'FFFFFF', 'CC': 0, 'STEPS': 3})
        self.assertEqual(result['memoryHex'][0x100C * 2:0x100F * 2], '000007')
        directory = self.backend.runs / job['jobId']
        self.assertTrue((directory / 'runs' / result['runId'] / 'result.json').is_file())

    def test_02_three_samples_all_files_and_emulator(self):
        for name, expected_name, address, size in [('01_basic', 'basic', 0x100C, 3),
                                                  ('02_index', 'index', 0x201B, 3),
                                                  ('03_storage', 'storage', 0, 0x14)]:
            with self.subTest(sample=name):
                job = self.backend.assemble('sic', self.sample(name)['source'])
                self.assertTrue(job['success'], job['diagnostics'])
                for suffix in ['parsed.tsv', 'intermediate.tsv', 'symtab.tsv', 'meta.txt', 'listing.tsv', 'obj']:
                    prefix = 'p2' if suffix in ['listing.tsv', 'obj'] else 'p1'
                    self.assertEqual((self.backend.runs / job['jobId'] / f'{prefix}.{suffix}').read_bytes(),
                                     (ROOT / 'samples/expected' / f'{name}.{suffix}').read_bytes())
                result = self.backend.run(job['jobId'])
                self.assertTrue(result['success'])
                values = result['registers']
                line = ' '.join(f'{key}={values[key]}' for key in ['A', 'X', 'L', 'PC', 'CC', 'STEPS'])
                memory = result['memoryHex'][address * 2:(address + size) * 2]
                actual = f'{line}\nMEM[{address:04X}:{size:04X}]={memory}\n'
                self.assertEqual(actual, (ROOT / 'tests' / f'emulator-{expected_name}.expected').read_text())

    def test_03_xe_output_and_server_side_execution_rejection(self):
        job = self.backend.assemble('sicxe', self.sample('xe_features', 'sicxe')['source'])
        self.assertTrue(job['success'], job['diagnostics'])
        self.assertEqual(job['objectCode'], (ROOT / 'tests/xe-features.obj.expected').read_text())
        self.assertNotIn('parsed', job['artifacts'])
        with self.assertRaises(RequestError) as error:
            self.backend.run(job['jobId'])
        self.assertEqual(error.exception.status, 409)
        self.assertIn('기본 SIC 전용', str(error.exception))

    def test_04_compile_errors_block_execution_and_are_isolated(self):
        duplicate = self.backend.assemble('sic', (ROOT / 'tests/duplicate.asm').read_text())
        self.assertFalse(duplicate['success'])
        self.assertEqual(len(duplicate['stages']), 1)
        self.assertIn('duplicate label', '\n'.join(duplicate['diagnostics']))
        undefined = self.backend.assemble('sic', (ROOT / 'tests/undefined.asm').read_text())
        self.assertFalse(undefined['success'])
        self.assertIn('undefined symbol', '\n'.join(undefined['diagnostics']))
        self.assertNotEqual(duplicate['jobId'], undefined['jobId'])
        with self.assertRaises(RequestError):
            self.backend.run(undefined['jobId'])

    def test_05_runtime_error_clears_state_and_device_prefix_is_separated(self):
        job = self.backend.assemble('sic', self.sample('02_index')['source'])
        result = self.backend.run(job['jobId'], 1)
        self.assertFalse(result['success'])
        self.assertIn('step limit exceeded', result['diagnostics'])
        self.assertIsNone(result['registers'])
        self.assertIsNone(result['memoryHex'])
        io = self.backend.assemble('sic', (ROOT / 'tests/emulator-io.asm').read_text())
        result = self.backend.run(io['jobId'], stdin='Q')
        self.assertTrue(result['success'])
        self.assertEqual(result['registers']['A'], '000051')
        self.assertEqual(result['deviceOutput'], 'Q')
        self.assertEqual(result['deviceHex'], '51')
        self.assertEqual(result['registers']['STEPS'], 4)

    def test_06_input_validation_and_changed_object(self):
        for mode, source in [([], 'x'), ('sic', ''), ('sic', 'a' * 65537), ('sic', '\0')]:
            with self.assertRaises(RequestError):
                self.backend.assemble(mode, source)
        for bad_id in ['../build', 'a' * 31, None]:
            with self.assertRaises(RequestError):
                self.backend.job(bad_id)
        job = self.backend.assemble('sic', self.sample('01_basic')['source'])
        for limit in [0, 100001, True, '4']:
            with self.assertRaises(RequestError):
                self.backend.run(job['jobId'], limit)
        self.backend.artifact(job['jobId'], 'object').write_text('changed')
        with self.assertRaises(RequestError) as error:
            self.backend.run(job['jobId'])
        self.assertEqual(error.exception.status, 409)

    def test_07_http_errors_and_missing_binaries(self):
        self.assertEqual(self.request('/api/samples?mode=wrong')[0], 400)
        self.assertEqual(self.request('/api/assemble', {'mode': [], 'source': 'x'})[0], 400)
        self.assertEqual(self.request('/../../README.md')[0], 404)
        self.assertEqual(self.request('/api/assemble', {'mode': 'sic', 'source': 'x'},
                                      {'Content-Type': 'application/json', 'Origin': 'https://example.invalid'})[0], 403)

    def test_09_missing_binaries(self):
        unavailable = Backend(ROOT, self.work / 'missing', self.work / 'missing-runs')
        job = unavailable.assemble('sic', self.sample('01_basic')['source'])
        self.assertFalse(job['success'])
        self.assertEqual(job['stages'][0]['exitCode'], 127)

    def test_08_timeout_preserves_diagnostics(self):
        with patch('cli_adapter.subprocess.run', side_effect=subprocess.TimeoutExpired('pass1', 10, b'', b'partial')):
            job = self.backend.assemble('sic', self.sample('01_basic')['source'])
        self.assertFalse(job['success'])
        self.assertEqual(job['stages'][0]['exitCode'], 124)
        self.assertIn('time limit', '\n'.join(job['diagnostics']))


if __name__ == '__main__':
    unittest.main()
