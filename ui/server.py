#!/usr/bin/env python3
"""Single-origin local HTTP UI; Python standard library only."""
import argparse
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from cli_adapter import Backend, RequestError

STATIC = Path(__file__).resolve().parent / 'static'


class Handler(BaseHTTPRequestHandler):
    def __init__(self, *args, backend, **kwargs):
        self.backend = backend
        super().__init__(*args, **kwargs)

    def send(self, status, body, content_type='application/json; charset=utf-8', filename=None):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'self'; base-uri 'none'; frame-ancestors 'none'")
        if filename:
            self.send_header('Content-Disposition', f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(body)

    def json(self, status, obj):
        self.send(status, json.dumps(obj, ensure_ascii=False).encode('utf-8'))

    def do_GET(self):
        try:
            parsed = urlsplit(self.path)
            if parsed.path == '/api/samples':
                mode = parse_qs(parsed.query).get('mode', ['sic'])[0]
                self.json(200, {'samples': self.backend.samples(mode)})
            elif parsed.path == '/api/health':
                self.json(200, {'status': 'ok', 'executionMode': 'sic', 'stepSupported': False})
            elif parsed.path.startswith('/api/jobs/'):
                parts = parsed.path.strip('/').split('/')
                if len(parts) != 5 or parts[3] != 'artifacts':
                    raise RequestError('산출물을 찾을 수 없습니다.', 404)
                artifact = self.backend.artifact(parts[2], parts[4])
                self.send(200, artifact.read_bytes(), 'application/octet-stream', artifact.name)
            else:
                files = {'/': ('index.html', 'text/html; charset=utf-8'),
                         '/app.js': ('app.js', 'text/javascript; charset=utf-8'),
                         '/style.css': ('style.css', 'text/css; charset=utf-8')}
                if parsed.path not in files:
                    raise RequestError('페이지를 찾을 수 없습니다.', 404)
                filename, mime = files[parsed.path]
                self.send(200, (STATIC / filename).read_bytes(), mime)
        except RequestError as exc:
            self.json(exc.status, {'error': str(exc)})
        except OSError:
            self.json(500, {'error': '파일을 읽지 못했습니다.'})

    def do_POST(self):
        try:
            origin = self.headers.get('Origin')
            if origin and origin != f'http://{self.headers.get("Host")}':
                raise RequestError('다른 origin에서 요청할 수 없습니다.', 403)
            if self.headers.get('Content-Type', '').split(';')[0] != 'application/json':
                raise RequestError('JSON 요청이 필요합니다.', 415)
            try:
                length = int(self.headers.get('Content-Length', '0'))
            except ValueError:
                raise RequestError('잘못된 요청 길이입니다.') from None
            if not 0 < length <= 524288:
                raise RequestError('요청 크기가 올바르지 않습니다.', 413)
            try:
                body = json.loads(self.rfile.read(length))
            except (ValueError, UnicodeError):
                raise RequestError('잘못된 JSON입니다.') from None
            if not isinstance(body, dict):
                raise RequestError('JSON 객체가 필요합니다.')
            path = urlsplit(self.path).path
            if path == '/api/assemble':
                result = self.backend.assemble(body.get('mode'), body.get('source'))
            elif path == '/api/run':
                result = self.backend.run(body.get('jobId'), body.get('stepLimit', 100000), body.get('stdin', ''))
            else:
                raise RequestError('API를 찾을 수 없습니다.', 404)
            self.json(200, result)
        except RequestError as exc:
            self.json(exc.status, {'error': str(exc)})
        except OSError:
            self.json(500, {'error': '작업 파일을 읽거나 저장하지 못했습니다.'})


def make_server(host, port, backend=None):
    return ThreadingHTTPServer((host, port), partial(Handler, backend=backend or Backend()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8000)
    args = parser.parse_args()
    with make_server(args.host, args.port) as server:
        print(f'SIC 어셈블러: http://{args.host}:{args.port}', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
