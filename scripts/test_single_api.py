"""Smoke-test direct Vercel-style handler paths against actual workbook."""
import sys,threading,urllib.request,json
from pathlib import Path
from http.server import HTTPServer
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'api'))
from index import handler
ROOT=Path(__file__).resolve().parents[1]
manifest=ROOT/'data'/'master_manifest.json'
EXPECTED=json.loads(manifest.read_text())['records']['total'] if manifest.is_file() else None
server=HTTPServer(('127.0.0.1',0),handler)
t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
try:
 for endpoint in ('health','status','validation','data'):
  with urllib.request.urlopen(f'http://127.0.0.1:{server.server_port}/api/index?endpoint={endpoint}',timeout=30) as r:
   body=json.load(r)
   assert r.status==200,(endpoint,r.status)
   if endpoint=='status':
    assert body['validation']=='PASS' and body['records']>0 and (EXPECTED is None or body['records']==EXPECTED),body
    if EXPECTED is not None:assert body['source_workbook'] and body['source_workbook']['matches_bundled_workbook'] is True,body.get('source_workbook')
   if endpoint=='data':assert len(body['records'])>0 and (EXPECTED is None or len(body['records'])==EXPECTED),len(body['records'])
   if endpoint=='validation':assert body['status']=='PASS',body
   if endpoint=='health':assert body['ok'] is True,body
   print('PASS',endpoint)
 print('PASS all single-function endpoints and bundled workbook')
finally:server.shutdown();server.server_close()
