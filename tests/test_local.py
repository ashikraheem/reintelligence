"""Local preview of the deployed site: python3 tests/test_local.py  ->  http://127.0.0.1:8765

Serves public/ (index.html and the dashboard patches) and answers /api/... with the same
handler Vercel runs (api/index.py), reading data/master.xlsx. Use it to look at a freshly
built master before you commit it.
"""
import mimetypes
import os
import sys
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'api'))
from index import handler as ApiHandler  # noqa: E402

PUBLIC = (ROOT / 'public').resolve()
ALIASES = {'/api/status': 'status', '/api/data': 'data', '/api/validation': 'validation', '/api/health': 'health'}


class Handler(ApiHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        path = urlsplit(self.path).path
        if path.startswith('/api/'):
            if path.rstrip('/') in ALIASES:  # the vercel.json rewrites
                self.path = '/api/index?endpoint=' + ALIASES[path.rstrip('/')]
            return ApiHandler.do_GET(self)
        target = (PUBLIC / ('index.html' if path in ('', '/') else path.lstrip('/'))).resolve()
        if not (target.is_file() and PUBLIC in target.parents):  # only files inside public/
            self.send_error(404)
            return
        body = target.read_bytes()
        self.send_response(200)
        self.send_header('Content-Type', mimetypes.guess_type(str(target))[0] or 'application/octet-stream')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == '__main__':
    port = int(os.environ.get('PORT', '8765'))
    print(f'Serving the dashboard at http://127.0.0.1:{port}  (Ctrl+C to stop)')
    ThreadingHTTPServer(('127.0.0.1', port), Handler).serve_forever()
