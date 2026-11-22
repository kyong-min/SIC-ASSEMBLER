"""macOS desktop entry point; the private HTTP service lives only with the window."""
from pathlib import Path
import sys
import threading

from cli_adapter import Backend
from server import make_server


def main():
    import webview

    root = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent.parent))
    data = Path.home() / 'Library' / 'Application Support' / 'SIC Assembler'
    backend = Backend(root=root, binaries=root / 'build', runs=data / 'runs')
    server = make_server('127.0.0.1', 0, backend)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        webview.settings['ALLOW_DOWNLOADS'] = True
        webview.create_window('SIC Assembler', f'http://127.0.0.1:{server.server_port}',
                              width=1440, height=940, min_size=(960, 640))
        webview.start(gui='cocoa', storage_path=str(data / 'webview'))
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=3)


if __name__ == '__main__':
    main()
