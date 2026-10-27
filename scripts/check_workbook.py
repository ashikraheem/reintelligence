#!/usr/bin/env python3
"""Validate the bundled Excel data; fail CI on structural errors."""
from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from lib.parser_base import rows_from_xlsx
path=ROOT/'data/master.xlsx'
try:
    rows,validation=rows_from_xlsx(path)
    print(json.dumps({k:validation[k] for k in ('status','record_count','sector_summary','counts','total_issues')},indent=2))
    assert validation['status']=='PASS', 'Workbook validation failed'
    assert len(rows)==validation['record_count'],'Row-count inconsistency'
    assert all(validation['sector_summary'][s]['rows']>0 for s in ('Residential','Office','Macro')),'Empty data sector'
except Exception as e:
    print('Validation failed: '+str(e),file=sys.stderr)
    sys.exit(1)
