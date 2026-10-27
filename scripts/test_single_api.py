"""Smoke-test direct Vercel-style handler paths against actual workbook."""
import sys,threading,urllib.request,json
from pathlib import Path
from http.server import HTTPServer
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'api'))
from index import handler
server=HTTPServer(('127.0.0.1',0),handler)
t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
try:
 for endpoint in ('health','status','validation','data'):
  with urllib.request.urlopen(f'http://127.0.0.1:{server.server_port}/api/index?endpoint={endpoint}',timeout=30) as r:
   body=json.load(r)
   assert r.status==200,(endpoint,r.status)
   if endpoint=='status':assert body['records']==13259 and body['validation']=='PASS',body
   if endpoint=='data':assert len(body['records'])==13259,len(body['records'])
   if endpoint=='validation':assert body['status']=='PASS',body
   if endpoint=='health':assert body['ok'] is True,body
   print('PASS',endpoint)
 print('PASS all single-function endpoints and bundled workbook')
finally:server.shutdown();server.server_close()
