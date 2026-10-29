#!/usr/bin/env python3
"""Is data/master.xlsx in step with the research database it was built from?

  1. data/master_manifest.json describes this exact file (SHA-256 and record counts).
  2. The file passes the same checks a fresh build must pass (scripts/build_master.py).
  3. If the source workbook named in the manifest can be found (the REPORTS folder, or --source),
     a fresh build from it gives exactly this file's content (build_master.py --check).
  4. --deep: the build also refuses broken inputs (no DB_Meta sheet, a formula without a cached
     value, text in a number cell, a duplicated key, a source that silently loses rows), using
     temporary copies of the source. Nothing in the project is modified.

Usage: python3 scripts/test_build_master.py [--source X.xlsx] [--reports DIR] [--deep] [--require-source]
CI runs it without the REPORTS folder: steps 1-2 run and step 3 is reported as skipped.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT))
import build_master as bm  # noqa: E402
from lib.parser_base import rows_from_xlsx  # noqa: E402

MASTER = ROOT / 'data' / 'master.xlsx'
MANIFEST = ROOT / 'data' / 'master_manifest.json'
BUILD = ROOT / 'scripts' / 'build_master.py'
failures = []


def ok(msg):
    print('PASS ' + msg)


def fail(msg):
    print('FAIL ' + msg)
    failures.append(msg)


def run_build(*args):
    r = subprocess.run([sys.executable, str(BUILD), *map(str, args)], cwd=str(ROOT), text=True, capture_output=True)
    return r.returncode, r.stdout + r.stderr


def manifest_checks():
    if not MASTER.is_file():
        fail('data/master.xlsx is missing')
        return None
    if not MANIFEST.is_file():
        fail('data/master_manifest.json is missing: run python3 scripts/build_master.py once')
        return None
    m = json.loads(MANIFEST.read_text())
    sha = bm.sha256_file(MASTER)
    if m.get('output', {}).get('sha256') == sha:
        ok(f'manifest describes data/master.xlsx (sha256 {sha[:12]})')
    else:
        fail('data/master.xlsx changed without rebuilding the manifest (was it replaced by hand?): '
             'rebuild with scripts/build_master.py')
    rows, validation = rows_from_xlsx(str(MASTER))
    if validation['status'] == 'PASS':
        ok(f'dashboard loader accepts the workbook ({len(rows):,} records)')
    else:
        fail(f'dashboard loader rejects the workbook: {validation.get("counts")}')
    probs, counts = bm.check_master_file(MASTER)
    if probs.errors:
        fail(f'{len(probs.errors)} build-check problem(s), e.g. {probs.errors[:3]}')
    else:
        ok('workbook passes the build checks (ids, keys, units, periods, dashboard metrics and geographies)')
    want = m.get('records', {})
    if all(want.get(k) == v for k, v in counts.items()):
        ok(f'record counts match the manifest {counts}')
    else:
        fail(f'record counts {counts} differ from the manifest {want}')
    return m


def find_source(m, args):
    if args.source:
        return Path(args.source).expanduser()
    name = (m or {}).get('source', {}).get('file')
    if not name:
        return None
    for d in (Path(args.reports).expanduser(), bm.DEFAULT_REPORTS):
        if (d / name).is_file():
            return d / name
    return None


def source_check(m, src):
    want = m.get('source', {}).get('sha256') if m else None
    if want and bm.sha256_file(src) != want:
        print(f'NOTE {src.name} has changed since data/master.xlsx was built (rebuild to pick up the edits)')
    code, out = run_build('--source', src, '--check')
    if code == 0:
        ok(f'a fresh build from {src.name} matches data/master.xlsx exactly')
    else:
        fail(f'data/master.xlsx is out of step with {src.name}:\n' + out.strip())


# ------------------------------------------------------------------ --deep: the build must refuse broken inputs

def _parts(path):
    book = bm.Workbook(path)
    return book.sheets


def _rewrite(src, dst, edits=None, workbook_edit=None):
    edits = edits or {}
    with zipfile.ZipFile(str(src)) as zin, zipfile.ZipFile(str(dst), 'w', zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            data = zin.read(info.filename)
            if info.filename in edits:
                new = edits[info.filename](data.decode('utf-8'))
                if new == data.decode('utf-8'):
                    raise RuntimeError(f'test mutation did not apply to {info.filename}')
                data = new.encode('utf-8')
            if workbook_edit and info.filename == 'xl/workbook.xml':
                data = workbook_edit(data.decode('utf-8')).encode('utf-8')
            zout.writestr(info, data)


FIRST_FORMULA = re.compile(r'(<c r="[A-Z]+(\d+)"[^>]*>)(<f[^>]*>.*?</f>|<f[^>]*/>)<v>[^<]*</v>(</c>)', re.S)


def _first_value_formula(xml):
    for m in FIRST_FORMULA.finditer(xml):
        if int(m.group(2)) > 4:
            return m
    raise RuntimeError('no formula cell found to mutate')


def deep_checks(src):
    sheets = _parts(src)
    meta = bm.db_meta(bm.Workbook(src))
    merged_part, occ_part = sheets[meta['table:merged']], sheets[meta['table:occupier']]

    def strip_cache(x):
        m = _first_value_formula(x)
        return x[:m.start()] + m.group(1) + m.group(3) + m.group(4) + x[m.end():]

    def text_value(x):
        m = _first_value_formula(x)
        ref = re.match(r'<c r="([A-Z]+\d+)"', m.group(1)).group(1)
        return x[:m.start()] + f'<c r="{ref}" t="inlineStr"><is><t>n/a</t></is></c>' + x[m.end():]

    def dup_key(x):
        rows = re.findall(r'<row r="(\d+)"[^>]*>(.*?)</row>', x, re.S)
        a5 = next(body for r, body in rows if r == '5')
        a5_cell = re.search(r'<c r="A5"[^>]*>.*?</c>', a5, re.S).group(0)
        a6_cell = re.search(r'<c r="A6"[^>]*>.*?</c>', x, re.S).group(0)
        return x.replace(a6_cell, a5_cell.replace('r="A5"', 'r="A6"'), 1)

    def drop_tail(x, n=200):
        nums = sorted(int(r) for r in re.findall(r'<row r="(\d+)"', x))
        cut = set(nums[-n:])
        return re.sub(r'<row r="(\d+)"[^>]*>.*?</row>', lambda m: '' if int(m.group(1)) in cut else m.group(0), x, flags=re.S)

    cases = [
        ('a missing DB_Meta sheet', dict(workbook_edit=lambda x: re.sub(r'<sheet [^>]*name="DB_Meta"[^>]*/>', '', x)), 'no DB_Meta sheet'),
        ('a formula without a cached value', dict(edits={merged_part: strip_cache}), 'without a cached value'),
        ('text in a number cell', dict(edits={merged_part: text_value}), 'is not a number cell'),
        ('a duplicated key', dict(edits={merged_part: dup_key}), 'appears 2 times'),
        ('200 occupier rows missing', dict(edits={occ_part: drop_tail}), 'removes rows'),
    ]
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        out = td / 'master.xlsx'
        shutil.copyfile(str(MASTER), str(out))
        if MANIFEST.is_file():
            shutil.copyfile(str(MANIFEST), str(td / 'master_manifest.json'))
        for name, kw, expect in cases:
            bad = td / ('case.xlsx')
            _rewrite(src, bad, **kw)
            code, text = run_build('--source', bad, '--out', out, '--dry-run')
            if code == 1 and expect in text:
                ok(f'build refuses a source with {name}')
            else:
                fail(f'build did not refuse a source with {name} (exit {code}):\n{text.strip()[-600:]}')
        if bm.sha256_file(out) == bm.sha256_file(MASTER):
            ok('refused builds left the target workbook untouched')
        else:
            fail('a refused build changed the target workbook')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--source', help='research database workbook (default: the one named in the manifest)')
    ap.add_argument('--reports', default=str(bm.DEFAULT_REPORTS), help='REPORTS folder to look in')
    ap.add_argument('--deep', action='store_true', help='also check that broken inputs are refused (slower)')
    ap.add_argument('--require-source', action='store_true', help='fail if the source workbook cannot be found')
    a = ap.parse_args()
    m = manifest_checks()
    if m and (m.get('source') or {}).get('manual') and not a.source:
        print('NOTE data/master.xlsx is a manual copy (scripts/update_workbook.py), not a build of the research database')
        if a.require_source:
            fail('master.xlsx is not built from the research database: run python3 scripts/build_master.py')
        print('\n' + (f'{len(failures)} check(s) failed' if failures else 'PASS: manual master copy is consistent with its manifest'))
        return 1 if failures else 0
    src = find_source(m, a)
    if src and src.is_file():
        source_check(m, src)
        if a.deep:
            deep_checks(src)
    else:
        msg = 'source workbook not found (normal in CI): skipped the rebuild comparison'
        (fail if a.require_source else print)(('' if a.require_source else 'SKIP ') + msg)
    if failures:
        print(f'\n{len(failures)} check(s) failed')
        return 1
    print('\nPASS: data/master.xlsx is in step with its source')
    return 0


if __name__ == '__main__':
    sys.exit(main())
