#!/usr/bin/env python3
"""Safely stage a weekly Excel update; optionally commit and push it.

Usage:
  python scripts/update_workbook.py '/path/to/updated.xlsx'
  python scripts/update_workbook.py '/path/to/updated.xlsx' --publish

Uses only Python stdlib. Nothing is uploaded unless --publish is given.
"""
import argparse
import datetime
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'api'))
from parser_base import rows_from_xlsx
TARGET=ROOT/'data'/'master.xlsx'

def fingerprint(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for part in iter(lambda:f.read(1024*1024), b''):h.update(part)
    return h.hexdigest()

def verify(path):
    if not path.is_file():raise ValueError('Workbook not found: '+str(path))
    if path.suffix.lower()!='.xlsx':raise ValueError('Expected an .xlsx file')
    rows,v=rows_from_xlsx(path)
    if v['status']!='PASS':
        examples='; '.join(str(x) for x in v['issues'][:5])
        raise ValueError(f"Validation failed: {v['counts']} — {examples}")
    return len(rows),v

def git(*args):
    r=subprocess.run(['git',*args],cwd=ROOT,text=True,capture_output=True)
    if r.returncode:raise RuntimeError('git '+' '.join(args)+': '+(r.stderr.strip() or r.stdout.strip()))
    return r.stdout.strip()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('workbook',type=Path,help='Path to the edited 4-tab Excel workbook (README optional)')
    p.add_argument('--publish',action='store_true',help='git commit and git push after staging. Requires a configured repository.')
    a=p.parse_args()
    source=a.workbook.expanduser().resolve()
    print('Checking candidate workbook...',flush=True)
    new_count,new_report=verify(source)
    print(f"PASS: {new_count:,} rows; sector counts: {new_report['sector_summary']}; warnings: {new_report['counts'].get('WARNING',0)}")
    old_sha=fingerprint(TARGET) if TARGET.exists() else None
    new_sha=fingerprint(source)
    if old_sha==new_sha:
        print('No changes detected. The deployed dataset does not need an update.')
        return 0
    if TARGET.exists():
        old_count,_=verify(TARGET)
        if new_count<old_count:
            print(f'WARNING: candidate contains {old_count-new_count:,} fewer records than current master.',file=sys.stderr)
            if a.publish:raise ValueError('Refusing unattended publish of a lower-row-count dataset. Re-run without --publish, investigate, and commit manually if intentional.')
    TARGET.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=TARGET.parent,suffix='.xlsx',delete=False) as f:
        stage=Path(f.name)
    try:
        shutil.copyfile(source,stage)
        if fingerprint(stage)!=new_sha:raise ValueError('Checksum mismatch during copy')
        # Validate staged copy once more before making it live.
        verify(stage)
        os.replace(stage,TARGET)
    finally:
        if stage.exists():stage.unlink()
    print(f'Updated {TARGET.relative_to(ROOT)} successfully.')
    print('Workbook version (SHA-256): '+new_sha)
    if a.publish:
        if git('status','--porcelain','--','data/master.xlsx')=='':
            print('No Git change detected.');return 0
        git('add','--','data/master.xlsx')
        date=datetime.date.today().isoformat()
        git('commit','-m',f'Data refresh {date}: {new_count} observations')
        git('push')
        print('Pushed. Vercel will deploy the updated main branch if the repo is connected.')
    else:
        print('Next: commit and push data/master.xlsx using GitHub Desktop, or rerun with --publish.')
    return 0

if __name__=='__main__':
    try:sys.exit(main())
    except Exception as e:
        print('UPDATE FAILED: '+str(e),file=sys.stderr)
        sys.exit(1)
