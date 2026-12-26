"""Authenticated gateway for a dedicated ComfyUI instance. Expose only port 8190."""
import os, json, time, threading, secrets, urllib.request, urllib.error, urllib.parse
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import websocket
TOKEN = os.environ.get('VIDEO_BRIDGE_TOKEN', '')
if len(TOKEN) < 32:
    raise SystemExit('Set VIDEO_BRIDGE_TOKEN to a random secret of at least 32 chars')
BASE = 'http://127.0.0.1:8188'
progress = {}
lock = threading.Lock()
def watch():
    while True:
        try:
            ws = websocket.create_connection('ws://127.0.0.1:8188/ws?clientId=rvg-panel', timeout=60)
            current = None
            while True:
                raw = ws.recv()
                if not isinstance(raw, str):
                    continue
                event = json.loads(raw); data = event.get('data', {})
                if data.get('prompt_id'):
                    current = data['prompt_id']
                if current and event.get('type') in ('executing', 'progress', 'execution_start', 'execution_error'):
                    with lock:
                        old = progress.get(current, {})
                        if event['type'] == 'executing':
                            old = {'node': data.get('node'), 'message': 'Executing node ' + str(data.get('node'))}
                        old.update({k: data[k] for k in ('value','max','node') if k in data})
                        progress[current] = old
                        if len(progress) > 200:
                            progress.pop(next(iter(progress)))
        except Exception:
            time.sleep(3)
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass
    def do_GET(self):
        self.proxy()
    def do_POST(self):
        self.proxy()
    def proxy(self):
        if not secrets.compare_digest(self.headers.get('Authorization',''), 'Bearer '+TOKEN):
            self.send_error(401); return
        url = urllib.parse.urlsplit(self.path)
        if self.command == 'GET' and url.path == '/progress':
            with lock:
                body = json.dumps(progress.get(urllib.parse.parse_qs(url.query).get('id',[''])[0], {'message':'Queued / loading models. Progress appears during sampling.'})).encode()
            self.send_response(200); self.send_header('Content-Type','application/json'); self.end_headers(); self.wfile.write(body); return
        allowed = (self.command=='GET' and (url.path in ('/queue','/view') or url.path.startswith('/history/'))) or (self.command=='POST' and url.path in ('/prompt','/upload/image','/queue','/interrupt'))
        if not allowed:
            self.send_error(404); return
        size = int(self.headers.get('Content-Length',0))
        if size > 16*1024*1024:
            self.send_error(413); return
        body = self.rfile.read(size) if self.command=='POST' else None
        req = urllib.request.Request(BASE+self.path, data=body, method=self.command, headers={'Content-Type': self.headers.get('Content-Type','application/json')})
        try:
            with urllib.request.urlopen(req, timeout=120) as res:
                self.send_response(res.status); self.send_header('Content-Type',res.headers.get('Content-Type','application/octet-stream')); self.end_headers()
                while True:
                    chunk=res.read(1024*1024)
                    if not chunk: break
                    self.wfile.write(chunk)
        except urllib.error.HTTPError as err:
            self.send_response(err.code); self.end_headers(); self.wfile.write(err.read())
        except Exception:
            self.send_error(502,'ComfyUI unavailable')
if __name__=='__main__':
    threading.Thread(target=watch,daemon=True).start()
    ThreadingHTTPServer(('0.0.0.0',8190),Handler).serve_forever()
