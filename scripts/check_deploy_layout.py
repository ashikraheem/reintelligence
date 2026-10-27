"""Offline layout and Excel validation for Vercel's single-function version."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
config=json.loads((ROOT/'vercel.json').read_text())
assert 'outputDirectory' not in config, 'Avoid overriding public output directory'
assert (ROOT/'public/index.html').is_file()
assert (ROOT/'api/index.py').is_file()
assert (ROOT/'data/master.xlsx').is_file()
assert config['functions'].get('api/index.py'), 'One configured Python function required'
assert all(x['destination'].startswith('/api/index?endpoint=') for x in config['rewrites'])
s=(ROOT/'public/index.html').read_text()
assert all(f"/api/index?endpoint={name}" in s for name in ('status','data','validation'))
sys.path.insert(0,str(ROOT))
from api.index import load
state=load()
assert len(state['rows'])==13259
assert state['validation']['status']=='PASS'
print('PASS: one API handler, dashboard routes, 13,259 Excel records, structural validation')
