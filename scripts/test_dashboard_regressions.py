"""Offline headless JavaScript regression suite for Residential and City Comparison."""
import json,sys,subprocess,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from lib.parser_base import rows_from_xlsx
rows,validation=rows_from_xlsx(root/'data/master.xlsx')
assert validation['status']=='PASS', validation
node_test=Path(__file__).with_name('test_dashboard_regressions.cjs')
with tempfile.NamedTemporaryFile('w',suffix='.json',delete=False) as f:
 json.dump(rows,f); name=f.name
try:
 result=subprocess.run(['node',str(node_test),str(root),name],text=True,capture_output=True,timeout=90)
 print(result.stdout,end='')
 if result.returncode:print(result.stderr,file=sys.stderr)
 assert result.returncode==0, 'Chart regression suite failed'
finally:Path(name).unlink(missing_ok=True)
