"""Preflight for Vercel static + Python Functions layout."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
config=json.loads((ROOT/'vercel.json').read_text())
assert 'outputDirectory' not in config, 'Do not override outputDirectory; static public/ and Python Functions must both build'
assert 'rewrites' not in config, 'No homepage rewrite required for public/index.html'
assert (ROOT/'public'/'index.html').is_file()
for route in ('index','health','status','data','validation'):
    assert (ROOT/'api'/f'{route}.py').is_file(), route
assert (ROOT/'data'/'master.xlsx').is_file()
import sys
sys.path.insert(0,str(ROOT))
from api.index import load
s=load()
assert len(s['rows'])==13259
assert s['validation']['status']=='PASS'
print('PASS: correct routing layout and 13,259 workbook records; Vercel still requires live verification')
