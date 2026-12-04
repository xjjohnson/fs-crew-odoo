"""Pretends to be GitHub's release API for the end-to-end test. Serves files from ./release/."""
import json, os, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
ROOT = os.environ.get('FAKE_RELEASE_DIR') or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'release')
PORT = 9099
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        auth = self.headers.get('Authorization')
        if self.path == '/repos/xjjohnson/fs-crew-odoo/releases/latest':
            meta = json.load(open(os.path.join(ROOT, 'release.json')))
            base = f'http://127.0.0.1:{PORT}'
            meta['assets'] = [{'name': n, 'url': f'{base}/assets/{n}'} for n in sorted(os.listdir(ROOT)) if n.startswith('fs_crew-')]
            body = json.dumps(meta).encode(); self.send_response(200); self.send_header('Content-Type','application/json')
        elif self.path.startswith('/assets/'):
            fn = os.path.join(ROOT, os.path.basename(self.path))
            if not os.path.exists(fn): self.send_response(404); self.end_headers(); return
            body = open(fn,'rb').read(); self.send_response(200)
        else:
            self.send_response(404); self.end_headers(); return
        self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
HTTPServer(('127.0.0.1', PORT), H).serve_forever()
