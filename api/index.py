"""Vercel read-only Python Function. Source: bundled XLSX or Excel download URL.
No persistent local writes or uploads. Invalid upstream files never produce a successful data response.
"""
import os, sys, json, time, hashlib, tempfile, urllib.request, urllib.error
from urllib.parse import urlsplit, parse_qs
from pathlib import Path
from http.server import BaseHTTPRequestHandler
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.parser_base import rows_from_xlsx

BASE = Path(__file__).resolve().parents[1]
LOCAL = BASE / 'data' / 'master.xlsx'
REMOTE = os.environ.get('EXCEL_DOWNLOAD_URL', '').strip()
CACHE_SECONDS = max(15, min(int(os.environ.get('EXCEL_POLL_SECONDS','60')), 3600))
MAX_BYTES = 20_000_000
STATE = {'until':0, 'rows':None, 'validation':None, 'version':None, 'updated':None, 'error':None}
MANIFEST = BASE / 'data' / 'master_manifest.json'

def source_workbook(version):
    """Which research-database workbook the bundled master.xlsx was built from (data/master_manifest.json)."""
    if REMOTE:
        return None
    try:
        m=json.loads(MANIFEST.read_text())
    except Exception:
        return None
    src=m.get('source') or {}
    return {'file':src.get('file'),'database_version':src.get('database_version'),'database_built_at':src.get('database_built_at'),
            'source_sha256':src.get('sha256'),'builder':m.get('builder'),
            'matches_bundled_workbook':(m.get('output') or {}).get('sha256')==version}

def load(force=False):
    now=time.time()
    if not force and STATE['rows'] is not None and now < STATE['until']:
        return STATE
    try:
        if REMOTE:
            if not REMOTE.startswith('https://'):
                raise ValueError('EXCEL_DOWNLOAD_URL must use HTTPS')
            request=urllib.request.Request(REMOTE,headers={'User-Agent':'RealEstateIntelligence/1.0','Accept':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,application/octet-stream'})
            with urllib.request.urlopen(request,timeout=12) as response:
                content=response.read(MAX_BYTES+1)
            if len(content)>MAX_BYTES: raise ValueError('Remote Excel exceeds 20 MB')
            with tempfile.NamedTemporaryFile(suffix='.xlsx',delete=True) as f:
                f.write(content); f.flush()
                rows,validation=rows_from_xlsx(f.name)
        else:
            content=LOCAL.read_bytes()
            rows,validation=rows_from_xlsx(LOCAL)
        if validation['status']!='PASS':
            raise ValueError('Workbook structural validation failed: '+str(validation.get('counts')))
        STATE.update(until=now+CACHE_SECONDS,rows=rows,validation=validation,version=hashlib.sha256(content).hexdigest(),updated=__import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat(),error=None)
    except Exception as e:
        STATE['error']=str(e)
        # Return a last-known-good copy only on warm instances, and mark it as stale.
        STATE['until']=now+min(15,CACHE_SECONDS)
        if STATE['rows'] is None: raise
    return STATE

class handler(BaseHTTPRequestHandler):
    def respond(self,obj,status=200):
        b=json.dumps(obj,ensure_ascii=False,separators=(',',':')).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Length',str(len(b)))
        self.end_headers();self.wfile.write(b)
    def do_GET(self):
        parsed=urlsplit(self.path)
        requested_path=parsed.path.rstrip('/')
        endpoint=parse_qs(parsed.query).get('endpoint', [''])[0]
        # Vercel currently deploys only /api/index. Support direct dispatch as
        # well as friendly /api/* aliases forwarded by vercel.json.
        path=('/api/'+endpoint) if endpoint in ('status','data','validation','health') else requested_path
        if path not in ['/api/status','/api/data','/api/validation','/api/health']:
            return self.respond({'error':'Not found'},404)
        try: s=load()
        except Exception as e:return self.respond({'error':'Excel source unavailable or invalid','detail':str(e),'ok':False},503)
        stale=s['error'] is not None
        if path=='/api/health':return self.respond({'ok':not stale,'stale':stale,'version':s['version']},200 if not stale else 503)
        if path=='/api/status':return self.respond({'version':s['version'],'last_loaded_at':s['updated'],'source':'Remote HTTPS Excel' if REMOTE else 'Bundled Excel snapshot','records':len(s['rows']),'validation':s['validation']['status'],'stale':stale,'error':s['error'],'refresh_interval_seconds':CACHE_SECONDS,'source_workbook':source_workbook(s['version'])})
        if path=='/api/validation':return self.respond({**s['validation'],'stale':stale,'source_error':s['error']})
        return self.respond({'records':s['rows'],'version':s['version'],'updated':s['updated'],'validation':s['validation']['status'],'stale':stale,'source_error':s['error']})
    def do_POST(self):
        return self.respond({'error':'Vercel deployments do not persist uploaded XLSX files. Update the linked Excel file or redeploy bundled master.xlsx.'},405)
