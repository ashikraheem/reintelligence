import json,sys
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'api'))
from index import load
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def do_GET(self):
  path=self.path.split('?')[0]
  if path=='/':
   data=(ROOT/'public/index.html').read_bytes();typ='text/html';status=200
  else:
   s=load()
   if path=='/api/status':o={'version':s['version'],'last_loaded_at':s['updated'],'records':len(s['rows']),'validation':s['validation']['status'],'stale':bool(s['error'])}
   elif path=='/api/data':o={'records':s['rows'],'version':s['version'],'updated':s['updated'],'validation':s['validation']['status']}
   elif path=='/api/validation':o=s['validation']
   else:o={'error':'not found'}
   data=json.dumps(o).encode();typ='application/json';status=200 if path in ['/api/status','/api/data','/api/validation'] else 404
  self.send_response(status);self.send_header('Content-Type',typ);self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
if __name__=='__main__':ThreadingHTTPServer(('127.0.0.1',8765),Handler).serve_forever()
