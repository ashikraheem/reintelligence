"""End-to-end workbook + chart dataset tests; requires Python 3 and Node.js."""
import json, subprocess, sys, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from lib.parser_base import rows_from_xlsx
rows,validation=rows_from_xlsx(ROOT/'data/master.xlsx')
if validation['status']!='PASS':raise SystemExit('FAIL: master workbook structural validation')
with tempfile.TemporaryDirectory() as td:
    filename=Path(td)/'rows.json'
    filename.write_text(json.dumps(rows),encoding='utf-8')
    for script in ['test_office_budget.cjs','test_budget_derivations.cjs']:
        subprocess.run(['node',str(ROOT/'scripts'/script),str(ROOT),str(filename)],check=True)
print('PASS: source records',len(rows),'- Price Bands render every view; the band layer is complete, labelled and adds up (no figure derived in the browser)')
