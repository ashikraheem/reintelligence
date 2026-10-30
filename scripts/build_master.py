#!/usr/bin/env python3
"""Build data/master.xlsx (the Vercel dashboard's workbook) from the research database.

The research database is India_Real_Estate_Intelligence_Database_v2_x.xlsx in the REPORTS
folder: the same workbook the IREI dashboard sync reads (REPORTS/IREI_dashboard_sync). This
script turns it into the 22-column Residential_DB / Office_DB / Macro_DB layout the Vercel
app reads, so both dashboards show the same numbers from the same file.

Usage (from the project root):
  python3 scripts/build_master.py                 newest v2.x workbook in ../REPORTS -> data/master.xlsx
  python3 scripts/build_master.py --source X.xlsx build from a specific workbook
  python3 scripts/build_master.py --dry-run       build, validate and show what would change; write nothing
  python3 scripts/build_master.py --check         exit 2 if data/master.xlsx is not exactly what the source builds
  python3 scripts/build_master.py --publish       also commit and push data/master.xlsx + data/master_manifest.json

Other options: --reports DIR, --out PATH, --manifest PATH, --allow-shrink, --force, --json.

Exit codes: 0 = built / already in step, 1 = error (nothing written), 2 = --check found a difference.

Python 3.8+ standard library only (no openpyxl), like the rest of the project.

How each master row is made (reverse-engineered from the v2.3 -> master.xlsx release and
verified cell by cell: every one of the 13,259 rows and all 22 columns match):

  M|...       merged figures      <- MRG_Long (the DB_Meta 'table:merged' sheet), one row each,
                                     split into Residential_DB / Office_DB by its 'sector'.
  KF|/ANR|... price bands         <- DB_Bands ('table:bands'): a COUNT row (units) and a SHARE row (%)
                                     per band, whichever the band has; Residential_DB.
  KF|/ANR|...|OCC occupier mix    <- DB_Occupier ('table:occupier'); Office_DB.
  SOURCE|...  publisher extras    <- PANEL_Preferred: every preferred publisher point that is not
                                     already in a merged figure, a band share or an occupier share.
  Macro rows                      <- DB_Macro ('table:macro'); Macro_DB.

Only cached cell values are read (numbers keep their stored text, so nothing is re-rounded). If a
formula cell has no cached value (the workbook was saved by a tool that does not recalculate), the
build stops: open the workbook in Excel, let it recalculate, save, and run again.
"""
import argparse
import glob
import hashlib
import json
import math
import os
import posixpath
import re
import subprocess
import sys
import tempfile
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter, OrderedDict, defaultdict
from pathlib import Path

BUILDER_VERSION = '1.2'
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / 'data' / 'master.xlsx'
DEFAULT_REPORTS = Path(os.environ.get('IREI_REPORTS_DIR', str(ROOT.parent / 'REPORTS')))
SOURCE_GLOB = 'India_Real_Estate_Intelligence_Database_*.xlsx'

NS = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main',
      'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
      'rel': 'http://schemas.openxmlformats.org/package/2006/relationships'}

COLS = 'ABCDEFGHIJKLMNOPQRSTUV'
HEADERS = ['Record ID', 'Geography', 'Geography scope', 'Frequency', 'Period', 'Period end', 'Metric',
           'Segment dimension', 'Segment', 'Band minimum INR lakh', 'Band maximum INR lakh', 'Value', 'Unit',
           'Value classification', 'Publisher', 'Calculation / selection method', 'Publisher A value',
           'Publisher B value', 'Source A', 'Source B / URL', 'Verification / caveat', 'Record key']
NUMERIC_COLS = set('JKLQR')
COL_WIDTHS = [23, 22, 20, 15, 17, 18, 33, 23, 29, 17, 17, 19, 18, 28, 25, 43, 20, 20, 46, 48, 62, 49]
DATA_SHEETS = ['Residential_DB', 'Office_DB', 'Macro_DB']

# Source tables (names of the columns this build needs; extra columns are ignored).
REQUIRED = {
    'merged': ['key', 'geo', 'sector', 'metric', 'unit', 'freq', 'period', 'period_end', 'value', 'method',
               'kf_value', 'anr_value', 'kf_src', 'anr_src', 'note'],
    'bands': ['key', 'measure', 'publisher', 'period_type', 'period', 'period_end', 'city', 'segment',
              'band_lo', 'band_hi', 'share_pct', 'units', 'share_source', 'total_source', 'url', 'note'],
    'occupier': ['key', 'publisher', 'period_type', 'period', 'period_end', 'city', 'taxonomy', 'segment',
                 'share_pct', 'share_source', 'total_source'],
    'macro': ['key', 'series', 'geography', 'period_type', 'period', 'value', 'unit', 'source', 'source_url',
              'verification', 'note'],
    'panel': ['publisher', 'report_id', 'source_file', 'page', 'period', 'period_type', 'city', 'sector',
              'metric', 'segment', 'value', 'unit', 'basis', 'note', 'series_key'],
}
# Columns that may be missing from a table header entirely only because no row uses them.
OPTIONAL_HEADER = {'merged': {'note'}, 'bands': {'note', 'url'}, 'occupier': {'total_source'}, 'macro': {'note', 'source_url'},
                   'panel': {'note'}}
PANEL_SHEET = 'PANEL_Preferred'

# Period type -> Frequency (column D).
GRID_FREQ = {'Calendar year': 'Annual', 'Fiscal year': 'Annual', 'Half-year': 'Half-yearly', 'Quarter': 'Quarterly',
             'Release period': 'Release period', 'Fiscal half-year': 'Half-yearly'}
MACRO_FREQ = {'Month': 'Monthly', 'Quarter': 'Quarterly', 'Fiscal year': 'Annual', 'Calendar year': 'Annual',
              'Half-year': 'Half-yearly', 'Survey year (Jul-Jun)': 'Annual', 'Event date': 'Event date',
              'Partial': 'Partial', 'Projection': 'Projection', 'Cumulative': 'Cumulative'}
MERGED_FREQS = {'Annual', 'Half-yearly', 'Quarterly'}
BAND_MEASURES = {'Launches', 'Sales', 'Unsold inventory', 'Months to sell'}

# PANEL_Preferred points that reach the dashboard through another table, so they are not repeated as SOURCE rows.
PANEL_SHARE_METRICS = {'Launch share', 'Sales share', 'Inventory share', 'Transactions share by sector',
                       'Transactions share by end-use', 'Net absorption share by sector'}
PANEL_MERGED_METRICS = {'Sales', 'Launches', 'Unsold inventory', 'Average price', 'Sales value', 'Completions',
                        'Vacancy', 'Net absorption', 'Average rent', 'Gross leasing'}
PANEL_SKIP_SECTORS = {'Affordability'}

# DB_Bands tiers that add printed figures up (v2.4): the band count / share is a sum, never a split.
BAND_TIER_TEXT = {
    'Report (sum of quarters)': {'COUNT': 'Sum of the two published quarters (band counts)',
                                 'SHARE': 'Half-year share = sum of the two published quarters / half-year total'},
    'Report (sum of cities)': {'COUNT': 'Sum of the published city band counts',
                               'SHARE': 'Share = sum of the published city band counts / sum of the city totals'},
    # v2.6: the completed band layer (research database Method_Notes 27-33). Label = how the figure was obtained.
    'Report (sum of half-years)': {'COUNT': 'Sum of the two published half-years (band counts)',
                                   'SHARE': 'Year share = sum of the two published half-years / year total'},
    'Report (same date)': {'COUNT': 'Published band figure at the same date (a December stock shown as Q4 / H2 / year)',
                           'SHARE': 'Published band share at the same date'},
    'Report (sum of bands)': {'COUNT': 'Sum of the published finer bands (e.g. Knight Frank >10 mn; ANAROCK 2026 2.5-4Cr + >4Cr)',
                              'SHARE': 'Share = sum of the published finer bands'},
}
# v2.6 tiers by origin: 'Derived (...)' = an identity of published figures; 'Modelled (...)' = the database's band model.
BAND_ORIGIN = {'Derived': ('DERIVED BAND (IDENTITY)', 'Identity of published figures'),
               'Modelled': ('MODELLED BAND ESTIMATE', 'Band model reconciled with every published band figure')}
BAND_HOW = {'identity': 'fixed by published figures', 'reconciliation': 'reconciled estimate',
            'sum of quarters': 'sum of the quarters', 'sum of half-years': 'sum of the half-years',
            'sum of cities': 'sum of the cities', 'same date': 'stock at the same date',
            'split of a printed aggregate band': 'part of a published aggregate band, split as the band model has it',
            'stock / 12-month sales': 'unsold stock / sales of the 12 months to that date x 12',
            'printed stock / printed 12-month sales': 'published stock / published sales of the 12 months to that date x 12',
            'stock / 12-month sales, months before 2018 pro-rated': 'unsold stock / 12-month sales (months before 2018 pro-rated from the published total)'}


def band_texts(tier, kind):
    """(classification N, method P) for a DB_Bands tier; None for the v2.3 / v2.4 tiers handled by BAND_TIER_TEXT."""
    m = re.match(r'^(Derived|Modelled) \((.+)\)$', tier or '')
    if not m:
        return None
    n, base = BAND_ORIGIN[m.group(1)]
    how = BAND_HOW.get(m.group(2), m.group(2))
    return n, f'{base}: {how}' + ('' if kind == 'COUNT' else ' (share of the period total)')
# Column O of a merged row = the publisher(s) whose printed figures for that period feed it. Rows that print nothing
# themselves (sums, weighted averages, months to sell, same-date stocks, the few 'Derived to add up' half-years) take the
# publishers of the merged rows they are built from (v2.5; v2.3 labelled all of them ANAROCK).
DERIVED_METHODS = {'Sum of merged cities', 'Top 7 + Ahmedabad', 'Sales-weighted average of merged cities',
                   'Stock-weighted average of merged cities', 'Derived from merged stock and sales', 'Same date as the half-year figure',
                   'Derived to add up', 'Consensus level, growth across a one-period gap',
                   # v2.6 fills of periods no publisher prints
                   'Stock-flow between the half-year ends', 'Half-year less the other quarter',
                   "Half-year split as the other cities' quarters", 'Interpolated between the half-year ends'}
CITIES7 = ['NCR', 'Mumbai/MMR', 'Bengaluru', 'Pune', 'Hyderabad', 'Chennai', 'Kolkata']
PUB_LABEL = {frozenset({'Knight Frank', 'ANAROCK'}): 'Knight Frank + ANAROCK', frozenset({'Knight Frank'}): 'Knight Frank',
             frozenset({'ANAROCK'}): 'ANAROCK'}
BAND_CAVEAT = 'Publisher price bands not harmonized; compare only identical band bounds, period basis, measure and geography. '
OCC_CAVEAT = 'Some source occupier shares do not sum to 100%; sector taxonomies differ.'

# What the dashboard reads by name (public/*.js). A build that loses any of these would leave blank charts.
DASHBOARD_NEEDS = {
    'Residential_DB': ['Launches', 'Sales', 'Unsold inventory', 'Months to sell', 'Average price', 'Sales value',
                       'Launches by budget band', 'Sales by budget band', 'Unsold inventory by budget band',
                       'Launches budget share', 'Sales budget share', 'Unsold inventory budget share'],
    'Office_DB': ['Gross leasing', 'Completions', 'Net absorption', 'Vacancy', 'Average rent', 'Office stock'],
    'Macro_DB': ['Policy repo rate (month-end)', 'CPI inflation, combined (YoY)', 'Real GDP growth',
                 'WALR - housing (outstanding loans, by occupation)', 'RBI HPI city index (2022-23=100)'],
}
DASHBOARD_GEOS = ['India (Top 7)', 'India (Top 8)', 'NCR', 'Mumbai/MMR', 'Bengaluru', 'Pune', 'Hyderabad', 'Chennai',
                  'Kolkata', 'Ahmedabad']

PERIOD_RULES = {  # Residential_DB / Office_DB period text by frequency
    'Annual': re.compile(r'^(\d{4}|FY\d{2})$'),
    'Half-yearly': re.compile(r'^H[12] (\d{4}|FY\d{2})$'),   # 'H1 FY23' = Apr-Sep 2022 (fiscal half-year, never merged)
    'Quarterly': re.compile(r'^Q[1-4] \d{4}$'),
    'Release period': re.compile(r'^(\d{4}|[HQ][1-4] \d{4}|9M \d{4})$'),
}
ISO_DATE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
ILLEGAL_XML = re.compile('[\\x00-\\x08\\x0b\\x0c\\x0e-\\x1f\\ufffe\\uffff]')
MAX_ABS = 1e15


class BuildError(Exception):
    """A problem that must stop the build; nothing is written."""


# --------------------------------------------------------------------------------------------- reading OOXML

def _colnum(ref):
    m = re.match(r'[A-Z]+', ref or '')
    if not m:
        return None
    n = 0
    for ch in m.group(0):
        n = n * 26 + ord(ch) - 64
    return n


class Workbook:
    """Minimal read-only .xlsx reader returning cached values as (kind, text)."""

    def __init__(self, path):
        self.path = Path(path)
        try:
            self.z = zipfile.ZipFile(str(self.path))
        except (zipfile.BadZipFile, OSError) as e:
            raise BuildError(f'{self.path.name}: not a readable .xlsx ({e})')
        bad = self.z.testzip()
        if bad:
            raise BuildError(f'{self.path.name}: corrupt ZIP entry {bad}')
        names = set(self.z.namelist())
        for part in ('xl/workbook.xml', 'xl/_rels/workbook.xml.rels'):
            if part not in names:
                raise BuildError(f'{self.path.name}: missing {part}')
        wb = ET.fromstring(self.z.read('xl/workbook.xml'))
        rels = ET.fromstring(self.z.read('xl/_rels/workbook.xml.rels'))
        rid = {r.get('Id'): r.get('Target') for r in rels.findall('rel:Relationship', NS)}
        self.sheets = OrderedDict()
        for s in wb.find('m:sheets', NS).findall('m:sheet', NS):
            t = rid.get(s.get('{%s}id' % NS['r']))
            if t is None:
                continue
            t = t.lstrip('/') if t.startswith('/') else posixpath.normpath(posixpath.join('xl', t))
            self.sheets[s.get('name')] = t
        self.shared = []
        if 'xl/sharedStrings.xml' in names:
            for si in ET.fromstring(self.z.read('xl/sharedStrings.xml')).findall('m:si', NS):
                ts = si.findall('m:t', NS) + [t for r in si.findall('m:r', NS) for t in r.findall('m:t', NS)]
                self.shared.append(''.join(t.text or '' for t in ts))
        self.uncached = Counter()  # sheet -> formula cells without a cached value

    def cells(self, sheet):
        """{row: {col: (kind, text)}}; kind is 's' text, 'n' number, 'b' boolean, 'e' error."""
        if sheet not in self.sheets:
            raise BuildError(f'{self.path.name}: sheet {sheet!r} not found')
        root = ET.fromstring(self.z.read(self.sheets[sheet]))
        data = root.find('m:sheetData', NS)
        out = {}
        if data is None:
            return out
        for row in data.findall('m:row', NS):
            rn = int(row.get('r'))
            d = {}
            for c in row.findall('m:c', NS):
                col = _colnum(c.get('r'))
                if col is None:
                    continue
                t = c.get('t', 'n')
                v = c.find('m:v', NS)
                f = c.find('m:f', NS)
                if t == 's':
                    val = ('s', self.shared[int(v.text)]) if v is not None and v.text is not None else None
                elif t == 'inlineStr':
                    i = c.find('m:is', NS)
                    ts = (i.findall('m:t', NS) + [x for r in i.findall('m:r', NS) for x in r.findall('m:t', NS)]) if i is not None else []
                    val = ('s', ''.join(x.text or '' for x in ts))
                elif t == 'str':
                    val = ('s', v.text or '') if v is not None else None
                elif t == 'b':
                    val = ('b', v.text) if v is not None else None
                elif t == 'e':
                    val = ('e', v.text if v is not None else '#ERR')
                else:
                    val = ('n', v.text) if v is not None and v.text not in (None, '') else None
                if val is None and f is not None:
                    self.uncached[sheet] += 1
                    val = ('e', '#NOCACHE')
                if val is not None and val[0] == 's' and val[1] == '':
                    val = None
                if val is not None:
                    d[col] = val
            out[rn] = d
        return out

    def table(self, sheet, first_header):
        """Rows under the header row whose column A is `first_header`, until column A is blank."""
        rows = self.cells(sheet)
        hdr_row = next((r for r in sorted(rows) if rows[r].get(1, (None, None))[1] == first_header), None)
        if hdr_row is None:
            raise BuildError(f'{self.path.name}: sheet {sheet!r} has no header row starting with {first_header!r}')
        hdr = {}
        for c, v in rows[hdr_row].items():
            if v[0] != 's':
                continue
            if v[1] in hdr.values():
                raise BuildError(f'{self.path.name}: sheet {sheet!r} has two {v[1]!r} columns')
            hdr[c] = v[1]
        out = []
        r = hdr_row + 1
        while r in rows and rows[r].get(1) is not None:
            rec = {hdr[c]: v for c, v in rows[r].items() if c in hdr}
            rec['_row'] = r
            out.append(rec)
            r += 1
        trailing = [x for x in rows if x > r and rows[x].get(1) is not None]
        return list(hdr.values()), out, trailing


# --------------------------------------------------------------------------------------------- choosing the source

def sha256_file(path):
    h = hashlib.sha256()
    with open(str(path), 'rb') as f:
        for part in iter(lambda: f.read(1 << 20), b''):
            h.update(part)
    return h.hexdigest()


def db_meta(book):
    if 'DB_Meta' not in book.sheets:
        raise BuildError(f'{book.path.name}: no DB_Meta sheet (not a v2.3+ dashboard-feed workbook)')
    _, rows, _ = book.table('DB_Meta', 'key')
    meta = OrderedDict()
    for r in rows:
        k = r.get('key', (None, None))[1]
        v = r.get('value', (None, None))[1]
        if k:
            meta[k] = v
    return meta


def find_source(reports_dir):
    """Newest database workbook with a DB_Meta sheet - the same rule the IREI dashboard sync uses."""
    reports_dir = Path(reports_dir)
    if not reports_dir.is_dir():
        raise BuildError(f'REPORTS folder not found: {reports_dir} (pass --source FILE or --reports DIR)')
    files = [Path(f) for f in glob.glob(str(reports_dir / SOURCE_GLOB)) if not Path(f).name.startswith('~$')]
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    skipped = []
    for f in files[:6]:
        try:
            book = Workbook(f)
            meta = db_meta(book)
            missing = [t for t in ('merged', 'bands', 'occupier', 'macro') if f'table:{t}' not in meta]
            if missing:
                skipped.append(f'{f.name}: DB_Meta lists no table for {", ".join(missing)}')
                continue
            return f, skipped
        except BuildError as e:
            skipped.append(str(e))
    raise BuildError(f'no usable {SOURCE_GLOB} in {reports_dir}' + ('; ' + '; '.join(skipped) if skipped else ''))


# --------------------------------------------------------------------------------------------- transforming

class Problems:
    def __init__(self):
        self.errors = []
        self.warnings = []

    def error(self, msg):
        self.errors.append(msg)

    def warn(self, msg):
        self.warnings.append(msg)


def s_(rec, k):
    v = rec.get(k)
    if v is None:
        return None
    return v[1]


def scope(geo):
    return 'Market aggregate' if geo.startswith('India') else 'City'


def _period_parts(p):
    m = re.match(r'^([HQ])([1-4]) (\d{4})$', p)
    if m:
        return m.group(1), int(m.group(2)), int(m.group(3))
    return ('Y', 1, int(p)) if re.match(r'^\d{4}$', p) else (None, None, None)


def _prev_periods(freq, p, n):
    """the n periods ending with p (p first), at frequency freq."""
    kind, i, y = _period_parts(p)
    if kind is None:
        return [p]
    per = {'Annual': 1, 'Half-yearly': 2, 'Quarterly': 4}[freq]
    out = []
    for _ in range(n):
        out.append(str(y) if kind == 'Y' else f'{kind}{i} {y}')
        i -= 1
        if i < 1:
            i, y = per, y - 1
    return out


def merged_publishers(recs):
    """key -> 'Knight Frank' / 'ANAROCK' / 'Knight Frank + ANAROCK' for every merged row (see DERIVED_METHODS).
    recs: dicts with key, geo, metric, freq, period, method, kf (bool), anr (bool). Unresolvable rows map to None."""
    by = {(r['geo'], r['metric'], r['freq'], r['period']): r for r in recs}
    sector = {r['key']: r.get('sector') for r in recs}
    memo = {}

    def comps(r):
        g, m, f, p, meth = r['geo'], r['metric'], r['freq'], r['period'], r['method']
        if meth == 'Sum of merged cities':
            cities = CITIES7 + (['Ahmedabad'] if g == 'India (Top 8)' else [])
            return [(c, m, f, p) for c in cities]
        if meth == 'Top 7 + Ahmedabad':
            return [('India (Top 7)', m, f, p), ('Ahmedabad', m, f, p)]
        if meth in ('Sales-weighted average of merged cities', 'Stock-weighted average of merged cities'):
            cities = CITIES7 + (['Ahmedabad'] if g == 'India (Top 8)' else [])
            w = 'Sales' if meth.startswith('Sales') else ('Office stock' if sector.get(r['key']) == 'Office' else 'Unsold inventory')
            return [(c, x, f, p) for c in cities for x in (m, w)]
        if meth == 'Derived from merged stock and sales':
            n = {'Annual': 1, 'Half-yearly': 2, 'Quarterly': 4}.get(f, 1)
            return [(g, 'Unsold inventory', f, p)] + [(g, 'Sales', f, q) for q in _prev_periods(f, p, n)] + [(g, 'Sales', 'Annual', p[-4:])]
        if meth == 'Same date as the half-year figure':
            kind, i, y = _period_parts(p)
            return [(g, m, 'Half-yearly', f'H{1 if i <= 2 else 2} {y}')] if kind == 'Q' else []
        if meth in ('Stock-flow between the half-year ends', 'Interpolated between the half-year ends', 'Half-year less the other quarter',
                    "Half-year split as the other cities' quarters"):
            kind, i, y = _period_parts(p)
            h = (1 if i <= 2 else 2) if kind == 'Q' else i
            prev_h = f'H2 {y - 1}' if h == 1 else f'H1 {y}'
            out = [(g, m, 'Half-yearly', f'H{h} {y}')]
            if meth in ('Stock-flow between the half-year ends', 'Interpolated between the half-year ends'):
                out.append((g, m, 'Half-yearly', prev_h))
            if meth == 'Stock-flow between the half-year ends':
                flows = ('Completions',) if sector.get(r['key']) == 'Office' else ('Launches', 'Sales')
                out += [(g, x, f, p) for x in flows]
            if meth == 'Half-year less the other quarter' and kind == 'Q':
                out += [(g, m, f, f'Q{j} {y}') for j in ((1, 2) if i <= 2 else (3, 4)) if j != i]
            if meth == "Half-year split as the other cities' quarters" and kind == 'Q':
                out += [(c, m, f, p) for c in CITIES7 + ['Ahmedabad'] if c != g]
            return out
        if meth == 'Derived to add up':
            kind, i, y = _period_parts(p)
            if kind == 'H':
                return [(g, m, 'Annual', str(y)), (g, m, 'Half-yearly', f'H{3 - i} {y}')]
            if kind == 'Q':
                return [(g, m, 'Half-yearly', f'H{1 if i <= 2 else 2} {y}')] + [(g, m, f, f'Q{j} {y}') for j in range(1, 5) if j != i]
            return [(g, m, 'Half-yearly', f'H{j} {y}') for j in (1, 2)]
        if meth == 'Consensus level, growth across a one-period gap':
            kind, i, y = _period_parts(p)
            per = {'Annual': 1, 'Half-yearly': 2, 'Quarterly': 4}.get(f, 1)
            prev = _prev_periods(f, p, 2)[1]
            nxt_i, nxt_y = (i + 1, y) if i < per else (1, y + 1)
            nxt = str(nxt_y) if kind == 'Y' else f'{kind}{nxt_i} {nxt_y}'
            return [(g, m, f, prev), (g, m, f, nxt)]
        return []

    def pubs(r, depth=0):
        k = r['key']
        if k in memo:
            return memo[k]
        own = {x for x, flag in (('Knight Frank', r['kf']), ('ANAROCK', r['anr'])) if flag}
        if r['method'] not in DERIVED_METHODS or depth > 12:
            memo[k] = own
            return own
        memo[k] = set()   # cycle guard
        out = set()
        for c in comps(r):
            cr = by.get(c)
            if cr is not None:
                out |= pubs(cr, depth + 1)
        # a derived row that also carries printed publisher figures (information columns) keeps its components' label;
        # if nothing resolves, the printed figures on the row itself are the best evidence
        memo[k] = out or own
        return memo[k]

    return {r['key']: PUB_LABEL.get(frozenset(pubs(r))) for r in recs}


def build_rows(book, meta, probs):
    """Return ({sheet: [row,...]}, families, source_counts). A row is {col: (kind, text)}."""
    tables = {}
    for name in ('merged', 'bands', 'occupier', 'macro'):
        sheet = meta.get(f'table:{name}')
        if not sheet:
            raise BuildError(f'DB_Meta has no table:{name}')
        hdr, rows, trailing = book.table(sheet, 'key')
        tables[name] = (sheet, hdr, rows, trailing)
    if PANEL_SHEET not in book.sheets:
        raise BuildError(f'{book.path.name}: sheet {PANEL_SHEET} missing')
    tables['panel'] = (PANEL_SHEET,) + book.table(PANEL_SHEET, 'publisher')

    for name, (sheet, hdr, rows, trailing) in tables.items():
        need = [c for c in REQUIRED[name] if c not in hdr and c not in OPTIONAL_HEADER.get(name, set())]
        if need:
            raise BuildError(f'{sheet}: missing column(s) {", ".join(need)}')
        if not rows:
            raise BuildError(f'{sheet}: no data rows under the header')
        if trailing:
            probs.error(f'{sheet}: {len(trailing)} row(s) after the first blank key cell would be ignored '
                        f'(first at row {trailing[0]}); remove the gap')
    if book.uncached:
        raise BuildError('formula cells without a cached value in ' +
                         ', '.join(f'{s} ({n})' for s, n in book.uncached.items()) +
                         ' - open the workbook in Excel, let it recalculate, save, and run again')

    def where(sheet, rec):
        return f'{sheet} row {rec.get("_row")}'

    def text(sheet, rec, k, required=True):
        v = rec.get(k)
        if v is None:
            if required:
                probs.error(f'{where(sheet, rec)}: {k} is empty')
            return None
        if v[0] == 'e':
            probs.error(f'{where(sheet, rec)}: {k} is an Excel error {v[1]}')
            return None
        t = v[1]
        if ILLEGAL_XML.search(t):
            probs.error(f'{where(sheet, rec)}: {k} contains control characters')
            return None
        return ('s', t)

    def number(sheet, rec, k, required=True):
        v = rec.get(k)
        if v is None:
            if required:
                probs.error(f'{where(sheet, rec)}: {k} is empty')
            return None
        if v[0] != 'n':
            probs.error(f'{where(sheet, rec)}: {k} = {v[1]!r} is not a number cell')
            return None
        try:
            x = float(v[1])
        except ValueError:
            probs.error(f'{where(sheet, rec)}: {k} = {v[1]!r} is not numeric')
            return None
        if not math.isfinite(x) or abs(x) >= MAX_ABS:
            probs.error(f'{where(sheet, rec)}: {k} = {v[1]} is out of range')
            return None
        return ('n', v[1])

    def put(row, col, val):
        if val is not None:
            row[col] = val

    out = {s: [] for s in DATA_SHEETS}
    fam = Counter()
    src_counts = {}

    # ---- merged figures (MRG_Long)
    sheet, hdr, rows, _ = tables['merged']
    src_counts['merged'] = len(rows)
    merged_by_sector = {'Residential': [], 'Office': []}
    pub_of = merged_publishers([dict(key=s_(r, 'key'), geo=s_(r, 'geo'), metric=s_(r, 'metric'), freq=s_(r, 'freq'),
                                     period=s_(r, 'period'), method=s_(r, 'method'), sector=s_(r, 'sector'),
                                     kf=(r.get('kf_value') or ('', ''))[0] == 'n', anr=(r.get('anr_value') or ('', ''))[0] == 'n')
                                for r in rows])
    for rec in rows:
        sector = s_(rec, 'sector')
        if sector not in merged_by_sector:
            probs.error(f'{where(sheet, rec)}: sector {sector!r} is neither Residential nor Office')
            continue
        key = text(sheet, rec, 'key')
        geo = text(sheet, rec, 'geo')
        freq = text(sheet, rec, 'freq')
        method = text(sheet, rec, 'method')
        if not (key and geo and freq and method):
            continue
        if freq[1] not in MERGED_FREQS:
            probs.error(f'{where(sheet, rec)}: freq {freq[1]!r} not one of {sorted(MERGED_FREQS)}')
        kf = number(sheet, rec, 'kf_value', required=False)
        anr = number(sheet, rec, 'anr_value', required=False)
        row = {}
        put(row, 'A', key)
        put(row, 'B', geo)
        put(row, 'C', ('s', scope(geo[1])))
        put(row, 'D', freq)
        put(row, 'E', text(sheet, rec, 'period'))
        put(row, 'F', text(sheet, rec, 'period_end'))
        put(row, 'G', text(sheet, rec, 'metric'))
        put(row, 'H', ('s', 'All'))
        put(row, 'I', ('s', 'All'))
        put(row, 'L', number(sheet, rec, 'value'))
        put(row, 'M', text(sheet, rec, 'unit'))
        put(row, 'N', ('s', 'PUBLISHER-SOURCED' if method[1].endswith(' only') else 'MODELLED CONSENSUS'))
        # the publisher(s) whose printed figures feed the row (derived rows: those of the rows they are built from)
        label = pub_of.get(key[1])
        if label is None:
            probs.error(f'{where(sheet, rec)}: no publisher input can be traced for {key[1]}')
            label = 'Knight Frank + ANAROCK' if kf and anr else 'Knight Frank' if kf else 'ANAROCK'
        put(row, 'O', ('s', label))
        put(row, 'P', method)
        put(row, 'Q', kf)
        put(row, 'R', anr)
        put(row, 'S', text(sheet, rec, 'kf_src', required=False))
        put(row, 'T', text(sheet, rec, 'anr_src', required=False))
        put(row, 'U', text(sheet, rec, 'note', required=False))
        put(row, 'V', key)
        if kf and not row.get('S'):
            probs.error(f'{where(sheet, rec)}: Knight Frank value without kf_src')
        if anr and not row.get('T'):
            probs.error(f'{where(sheet, rec)}: ANAROCK value without anr_src')
        expect = '|'.join(['M', geo[1], s_(rec, 'metric') or '', freq[1], s_(rec, 'period') or ''])
        if key[1] != expect:
            probs.warn(f'{where(sheet, rec)}: key {key[1]!r} does not follow M|geo|metric|freq|period')
        merged_by_sector[sector].append(row)
    out['Residential_DB'] += merged_by_sector['Residential']
    out['Office_DB'] += merged_by_sector['Office']
    fam['Residential_DB:M'] = len(merged_by_sector['Residential'])
    fam['Office_DB:M'] = len(merged_by_sector['Office'])

    # ---- price bands (DB_Bands) -> Residential_DB
    sheet, hdr, rows, _ = tables['bands']
    src_counts['bands'] = len(rows)
    n_count = n_share = 0
    for rec in rows:
        key = text(sheet, rec, 'key')
        measure = text(sheet, rec, 'measure')
        city = text(sheet, rec, 'city')
        ptype = s_(rec, 'period_type')
        if not (key and measure and city):
            continue
        if measure[1] not in BAND_MEASURES:
            probs.error(f'{where(sheet, rec)}: measure {measure[1]!r} not one of {sorted(BAND_MEASURES)}')
            continue
        if ptype not in GRID_FREQ:
            probs.error(f'{where(sheet, rec)}: period_type {ptype!r} has no frequency mapping')
            continue
        note = s_(rec, 'note')
        tier = s_(rec, 'tier')
        common = {}
        put(common, 'B', city)
        put(common, 'C', ('s', scope(city[1])))
        put(common, 'D', ('s', GRID_FREQ[ptype]))
        put(common, 'E', text(sheet, rec, 'period'))
        put(common, 'F', text(sheet, rec, 'period_end'))
        put(common, 'H', ('s', 'Budget / ticket-size'))
        put(common, 'I', text(sheet, rec, 'segment'))
        put(common, 'J', number(sheet, rec, 'band_lo', required=False))
        put(common, 'K', number(sheet, rec, 'band_hi', required=False))
        put(common, 'O', text(sheet, rec, 'publisher'))
        put(common, 'S', text(sheet, rec, 'share_source', required=False))
        # Source B: the report the band total came from; a press-release band with no report total keeps its URL.
        put(common, 'T', text(sheet, rec, 'total_source', required=False) or text(sheet, rec, 'url', required=False))
        put(common, 'U', ('s', BAND_CAVEAT + (note or '')))
        units = number(sheet, rec, 'units', required=False)
        share = number(sheet, rec, 'share_pct', required=False)
        if units is None and share is None:
            probs.error(f'{where(sheet, rec)}: band has neither units nor share_pct')
            continue
        mts = measure[1] == 'Months to sell'
        for kind, val in (('COUNT', units), ('SHARE', None if mts else share)):
            if val is None:
                continue
            g = f'{measure[1]} by budget band' if kind == 'COUNT' else f'{measure[1]} budget share'
            row = dict(common)
            row['A'] = ('s', f'{key[1]}|{kind}')
            row['G'] = ('s', g)
            row['L'] = val
            row['M'] = ('s', 'months' if mts else 'units' if kind == 'COUNT' else '%')
            summed = BAND_TIER_TEXT.get(tier)
            v26 = band_texts(tier, kind)
            if v26:
                row['N'], row['P'] = ('s', v26[0]), ('s', v26[1])
            else:
                row['N'] = ('s', 'PUBLISHER BAND / DERIVED' if kind == 'COUNT' or summed else 'PUBLISHER BAND')
                row['P'] = ('s', summed[kind] if summed else
                            'Reported / share-derived band count' if kind == 'COUNT' else 'Published budget share')
            row['V'] = ('s', f'{key[1]}|{g}')
            out['Residential_DB'].append(row)
            if kind == 'COUNT':
                n_count += 1
            else:
                n_share += 1
    fam['Residential_DB:bands COUNT'] = n_count
    fam['Residential_DB:bands SHARE'] = n_share

    # ---- PANEL_Preferred supplements (built now, appended after bands / occupier below)
    sheet, hdr, rows, _ = tables['panel']
    src_counts['panel'] = len(rows)
    supplements = {'Residential': [], 'Office': []}
    skipped_sectors = Counter()
    for rec in rows:
        sector = s_(rec, 'sector')
        metric = s_(rec, 'metric')
        segment = s_(rec, 'segment')
        if sector in PANEL_SKIP_SECTORS or metric in PANEL_SHARE_METRICS or (metric in PANEL_MERGED_METRICS and segment == 'All'):
            continue
        if sector not in supplements:
            skipped_sectors[sector] += 1
            continue
        ptype = s_(rec, 'period_type')
        if ptype not in GRID_FREQ:
            probs.error(f'{where(sheet, rec)}: period_type {ptype!r} has no frequency mapping')
            continue
        pub, period, city = text(sheet, rec, 'publisher'), text(sheet, rec, 'period'), text(sheet, rec, 'city')
        met, seg = text(sheet, rec, 'metric'), text(sheet, rec, 'segment')
        basis, rid, page = text(sheet, rec, 'basis'), text(sheet, rec, 'report_id'), text(sheet, rec, 'page')
        skey = text(sheet, rec, 'series_key')
        if not all((pub, period, city, met, seg, basis, rid, page, skey)):
            continue
        row = {}
        put(row, 'A', ('s', 'SOURCE|' + '|'.join([pub[1], period[1], city[1], met[1], seg[1]])))
        put(row, 'B', city)
        put(row, 'C', ('s', scope(city[1])))
        put(row, 'D', ('s', GRID_FREQ[ptype]))
        put(row, 'E', period)
        put(row, 'G', met)
        put(row, 'H', ('s', 'All' if seg[1] == 'All' else 'Publisher segment'))
        put(row, 'I', seg)
        put(row, 'L', number(sheet, rec, 'value'))
        put(row, 'M', text(sheet, rec, 'unit'))
        put(row, 'N', ('s', 'PUBLISHER SUPPLEMENT'))
        put(row, 'O', pub)
        put(row, 'P', ('s', f'{basis[1]}; original period basis {ptype}'))
        put(row, 'S', ('s', f'{rid[1]} p{page[1]}'))
        put(row, 'T', text(sheet, rec, 'source_file', required=False))
        put(row, 'U', text(sheet, rec, 'note', required=False))
        put(row, 'V', skey)
        supplements[sector].append(row)
    for sec, n in skipped_sectors.items():
        probs.warn(f'{PANEL_SHEET}: {n} point(s) in sector {sec!r} have no dashboard sheet and were left out')

    out['Residential_DB'] += supplements['Residential']
    fam['Residential_DB:SOURCE'] = len(supplements['Residential'])

    # ---- occupier mix (DB_Occupier) -> Office_DB, then Office supplements
    sheet, hdr, rows, _ = tables['occupier']
    src_counts['occupier'] = len(rows)
    n = 0
    for rec in rows:
        key, city = text(sheet, rec, 'key'), text(sheet, rec, 'city')
        ptype = s_(rec, 'period_type')
        if not (key and city):
            continue
        if ptype not in GRID_FREQ:
            probs.error(f'{where(sheet, rec)}: period_type {ptype!r} has no frequency mapping')
            continue
        row = {}
        put(row, 'A', ('s', key[1] + '|OCC'))
        put(row, 'B', city)
        put(row, 'C', ('s', scope(city[1])))
        put(row, 'D', ('s', GRID_FREQ[ptype]))
        put(row, 'E', text(sheet, rec, 'period'))
        put(row, 'F', text(sheet, rec, 'period_end'))
        put(row, 'G', ('s', 'Office occupier mix share'))
        put(row, 'H', text(sheet, rec, 'taxonomy'))
        put(row, 'I', text(sheet, rec, 'segment'))
        put(row, 'L', number(sheet, rec, 'share_pct'))
        put(row, 'M', ('s', '%'))
        put(row, 'N', ('s', 'PUBLISHER SEGMENT'))
        put(row, 'O', text(sheet, rec, 'publisher'))
        put(row, 'P', ('s', 'Publisher-specific occupier taxonomy'))
        put(row, 'S', text(sheet, rec, 'share_source', required=False))
        put(row, 'T', text(sheet, rec, 'total_source', required=False))
        put(row, 'U', ('s', OCC_CAVEAT))
        put(row, 'V', key)
        out['Office_DB'].append(row)
        n += 1
    fam['Office_DB:OCC'] = n
    out['Office_DB'] += supplements['Office']
    fam['Office_DB:SOURCE'] = len(supplements['Office'])

    # ---- macro (DB_Macro) -> Macro_DB
    sheet, hdr, rows, _ = tables['macro']
    src_counts['macro'] = len(rows)
    for rec in rows:
        key = text(sheet, rec, 'key')
        ptype = s_(rec, 'period_type')
        if not key:
            continue
        if ptype not in MACRO_FREQ:
            probs.error(f'{where(sheet, rec)}: macro period_type {ptype!r} has no frequency mapping')
            continue
        period = text(sheet, rec, 'period')
        ver = s_(rec, 'verification')
        note = s_(rec, 'note')
        if not ver:
            probs.error(f'{where(sheet, rec)}: verification is empty')
            continue
        row = {}
        put(row, 'A', key)
        put(row, 'B', text(sheet, rec, 'geography'))
        put(row, 'C', ('s', 'Country'))
        put(row, 'D', ('s', MACRO_FREQ[ptype]))
        put(row, 'E', period)
        put(row, 'F', period)
        put(row, 'G', text(sheet, rec, 'series'))
        put(row, 'H', ('s', 'All'))
        put(row, 'I', ('s', 'All'))
        put(row, 'L', number(sheet, rec, 'value'))
        put(row, 'M', text(sheet, rec, 'unit'))
        put(row, 'N', ('s', 'SOURCE REPORTED'))
        put(row, 'O', text(sheet, rec, 'source'))
        put(row, 'P', ('s', f'Original observation ({ptype})'))
        put(row, 'S', text(sheet, rec, 'source'))
        put(row, 'T', text(sheet, rec, 'source_url', required=False))
        put(row, 'U', ('s', ver + (' | ' + note if note else '')))
        put(row, 'V', key)
        out['Macro_DB'].append(row)
    fam['Macro_DB:macro'] = len(out['Macro_DB'])
    return out, fam, src_counts


# --------------------------------------------------------------------------------------------- validating

def validate(sheets, fam, src_counts, probs):
    validate_sheets(sheets, probs)
    validate_completeness(fam, src_counts, probs)


def validate_sheets(sheets, probs):
    """Checks the Vercel loader does not make, so a bad source cannot reach the dashboard."""
    for sheet in DATA_SHEETS:
        rows = sheets[sheet]
        if not rows:
            probs.error(f'{sheet}: no rows')
            continue
        ids, keys = Counter(), Counter()
        units = defaultdict(set)
        for i, r in enumerate(rows, start=2):
            for col in 'ABCDEGHILMNOPV':
                if col not in r:
                    probs.error(f'{sheet} output row {i} ({r.get("A", ("", "?"))[1]}): column {col} ({HEADERS[COLS.index(col)]}) is empty')
            for col, (kind, val) in r.items():
                if col in NUMERIC_COLS and kind != 'n':
                    probs.error(f'{sheet} output row {i}: column {col} is not numeric')
                if col not in NUMERIC_COLS and kind != 's':
                    probs.error(f'{sheet} output row {i}: column {col} should be text')
            ids[r.get('A', ('', ''))[1]] += 1
            keys[r.get('V', ('', ''))[1]] += 1
            units[r.get('G', ('', ''))[1]].add(r.get('M', ('', ''))[1])
            if sheet != 'Macro_DB':
                d, e = r.get('D', ('', ''))[1], r.get('E', ('', ''))[1]
                rule = PERIOD_RULES.get(d)
                if rule is None:
                    probs.error(f'{sheet} output row {i}: frequency {d!r} is not one of {sorted(PERIOD_RULES)}')
                elif not rule.match(e):
                    probs.error(f'{sheet} output row {i}: period {e!r} does not fit frequency {d!r}')
                if 'F' in r and not ISO_DATE.match(r['F'][1]):
                    probs.error(f'{sheet} output row {i}: period end {r["F"][1]!r} is not YYYY-MM-DD')
                if 'L' in r and r.get('A', ('', ''))[1].startswith('M|') and r.get('M', ('', ''))[1] in ('units', 'mn sq ft', 'INR/sq ft', 'INR/sq ft/month', 'INR crore', 'months'):
                    if float(r['L'][1]) < 0:
                        probs.error(f'{sheet} output row {i}: negative {r["G"][1]} ({r["L"][1]})')
        for k, n in ids.items():
            if n > 1:
                probs.error(f'{sheet}: Record ID {k!r} appears {n} times')
        for k, n in keys.items():
            if n > 1:
                probs.error(f'{sheet}: Record key {k!r} appears {n} times')
        for g, us in units.items():
            if len(us) > 1:
                probs.error(f'{sheet}: metric {g!r} has more than one unit: {sorted(us)}')
        present_metrics = set(units)
        present_geos = set(r.get('B', ('', ''))[1] for r in rows)
        for m in DASHBOARD_NEEDS[sheet]:
            if m not in present_metrics:
                probs.error(f'{sheet}: metric {m!r}, which the dashboard plots, is missing')
        if sheet != 'Macro_DB':
            for g in DASHBOARD_GEOS:
                if g not in present_geos:
                    probs.error(f'{sheet}: geography {g!r}, which the dashboard offers, is missing')


def validate_completeness(fam, src_counts, probs):
    """Every source row is accounted for."""
    if fam['Residential_DB:M'] + fam['Office_DB:M'] != src_counts['merged']:
        probs.error('some merged figures were not written (see errors above)')
    if fam['Office_DB:OCC'] != src_counts['occupier']:
        probs.error('some occupier rows were not written (see errors above)')
    if fam['Macro_DB:macro'] != src_counts['macro']:
        probs.error('some macro rows were not written (see errors above)')


# --------------------------------------------------------------------------------------------- writing

def _esc(t):
    return t.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def _t(text):
    pre = ' xml:space="preserve"' if text != text.strip() or '  ' in text or '\n' in text else ''
    return f'<t{pre}>{_esc(text)}</t>'


def data_sheet_xml(rows):
    parts = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
             '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">',
             '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>',
             '<sheetFormatPr defaultRowHeight="16"/><cols>']
    for i, w in enumerate(COL_WIDTHS, start=1):
        parts.append(f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>')
    parts.append('</cols><sheetData><row r="1" ht="34" customHeight="1">')
    for col, h in zip(COLS, HEADERS):
        parts.append(f'<c r="{col}1" s="1" t="inlineStr"><is>{_t(h)}</is></c>')
    parts.append('</row>')
    for n, r in enumerate(rows, start=2):
        parts.append(f'<row r="{n}">')
        for col in COLS:
            v = r.get(col)
            if v is None:
                continue
            kind, val = v
            if kind == 'n':
                parts.append(f'<c r="{col}{n}" s="2"><v>{val}</v></c>')
            else:
                parts.append(f'<c r="{col}{n}" t="inlineStr"><is>{_t(val)}</is></c>')
        parts.append('</row>')
    parts.append(f'</sheetData><autoFilter ref="A1:V{len(rows) + 1}"/></worksheet>')
    return ''.join(parts)


README_ROWS = [
    (1, 30, [('A', 1, 'INDIA REAL ESTATE INTELLIGENCE | MASTER DATABASES')]),
    (2, 30, [('A', 0, 'USER GUIDE & DATA DICTIONARY'), ('B', 0, 'Version: consolidated master workbook | README taxonomy + model methodology updated 27 October 2026')]),
    (4, 25, [('A', 1, '01  WORKBOOK OVERVIEW')]),
    (5, 33, [('A', 0, 'Purpose'), ('B', 0, 'Single working file with three consolidated sector datasets. This is an analytical consolidation, not independently certified source-level truth.')]),
    (6, 27, [('A', 0, 'Residential_DB'), ('B', 0, '8,135 records | launches, sales, unsold inventory, months to sell, pricing, and available budget-segment observations.')]),
    (7, 27, [('A', 0, 'Office_DB'), ('B', 0, '3,828 records | leasing/absorption, completions, stock, vacancy, rents, and available occupier/sector segments.')]),
    (8, 27, [('A', 0, 'Macro_DB'), ('B', 0, '1,296 records | available macroeconomic indicator observations, by reporting period and geography.')]),
    (9, 27, [('A', 0, 'Scope'), ('B', 0, 'National, aggregate and city-specific coverage differs by metric, publisher, period and frequency. Gaps do not imply zero.')]),
    (11, 25, [('A', 1, '02  HOW TO USE THE DATABASE')]),
    (12, 27, [('A', 0, 'Step 1 — Choose a tab'), ('B', 0, 'Use Residential_DB, Office_DB, or Macro_DB based on the indicator being analyzed.')]),
    (13, 27, [('A', 0, 'Step 2 — Filter'), ('B', 0, 'Filter Geography, Geography scope, Frequency, Period, Metric, Segment dimension and Segment.')]),
    (14, 27, [('A', 0, 'Step 3 — Check units'), ('B', 0, 'Always check Unit (column M); do not sum prices, percentages, vacancy rates or months to sell.')]),
    (15, 27, [('A', 0, 'Step 4 — Check status'), ('B', 0, 'Read Value classification (N), Publisher (O), Calculation / selection method (P), and caveats (U).')]),
    (16, 27, [('A', 0, 'Step 5 — Compare cautiously'), ('B', 0, 'Compare only matched geography, measure definition, time period, frequency and segment; avoid double-counting overlapping annual/half-year/quarter observations.')]),
    (17, 27, [('A', 0, 'Step 6 — Trace provenance'), ('B', 0, 'Source A (S), Source B / URL (T), and publisher-specific values (Q–R), when populated, help evaluate estimates.')]),
    (19, 25, [('A', 1, '03  COMMON COLUMN DICTIONARY')]),
    (20, 30, [('A', 0, 'A  Record ID'), ('B', 0, 'Row identifier; syntax depends on record family. See Section 06 below for exact patterns and examples.')]),
    (21, 27, [('A', 0, 'B  Geography'), ('B', 0, 'India, market aggregate, individual city or another covered reporting geography.')]),
    (22, 27, [('A', 0, 'C  Geography scope'), ('B', 0, 'Coverage classification; geographic universes may differ across publishers.')]),
    (23, 27, [('A', 0, 'D  Frequency'), ('B', 0, 'Annual, half-yearly, quarterly or source-specific frequency. Do not combine frequencies without an explicit aggregation rule.')]),
    (24, 27, [('A', 0, 'E  Period'), ('B', 0, 'Human-readable source reporting period.')]),
    (25, 27, [('A', 0, 'F  Period end'), ('B', 0, 'End date of the observation period, where available.')]),
    (26, 27, [('A', 0, 'G  Metric'), ('B', 0, 'Indicator name; use exact metric definitions when comparing or aggregating.')]),
    (27, 27, [('A', 0, 'H  Segment dimension'), ('B', 0, 'Segmentation category, for example residential ticket size or office occupier sector.')]),
    (28, 27, [('A', 0, 'I  Segment'), ('B', 0, 'Source-defined segment label. Budget ranges may differ between publishers.')]),
    (29, 27, [('A', 0, 'J–K  Budget minimum / maximum'), ('B', 0, 'Residential segment boundaries in INR lakh, where given; blank does not imply unbounded.')]),
    (30, 27, [('A', 0, 'L  Value'), ('B', 0, 'Observation / estimate; interpret using Unit and Value classification.')]),
    (31, 27, [('A', 0, 'M  Unit'), ('B', 0, 'Underlying unit (e.g. units, sq ft, INR, percent), depending on source and indicator.')]),
    (32, 48, [('A', 0, 'N  Value classification'), ('B', 0, 'MODELLED CONSENSUS = derived/adjusted estimate, NOT direct publisher fact. SOURCE REPORTED = copied official/source observation. PUBLISHER-SOURCED = source metric. PUBLISHER BAND / SEGMENT = source-specific category; PUBLISHER BAND / DERIVED = segment count inferred from shares. Check P for method.')]),
    (33, 27, [('A', 0, 'O  Publisher'), ('B', 0, 'Publisher(s) whose printed figures feed the row. Merged sums, weighted averages and other derived rows carry the publishers of the rows they are built from.')]),
    (34, 42, [('A', 0, 'P  Calculation / selection method'), ('B', 0, 'Explains the row-specific treatment: publisher arithmetic average, scaled to consensus, growth-based estimation, adjusted to add up, weighted average, or directly reported observation. Never assume one universal formula.')]),
    (35, 27, [('A', 0, 'Q–R  Publisher A / B value'), ('B', 0, 'Underlying comparison inputs for merged values, where present.')]),
    (36, 27, [('A', 0, 'S–T  Source A / Source B / URL'), ('B', 0, 'Publisher provenance and links / identifying references; availability varies.')]),
    (37, 27, [('A', 0, 'U  Verification / caveat'), ('B', 0, 'Qualifications, coverage inconsistencies or known reconciliation warnings.')]),
    (38, 27, [('A', 0, 'V  Record key'), ('B', 0, 'Composite observation key; useful for checking duplicates before integrating data.')]),
    (40, 25, [('A', 1, '04  METHODOLOGY & IMPORTANT WARNINGS')]),
    (41, 33, [('A', 0, 'Canonical figures'), ('B', 0, 'A consolidated row is not necessarily an independently verified canonical publisher value. Inspect original and merged classifications before publication.')]),
    (42, 33, [('A', 0, 'Publisher disagreement'), ('B', 0, 'Different geographic coverage, reporting definitions, vintages and methodologies can produce legitimate differences; do not average blindly.')]),
    (43, 27, [('A', 0, 'Flow vs stock'), ('B', 0, 'Launches, sales and completions are period flows; unsold inventory and office stock are point-in-time stocks; do not sum stock measures across periods.')]),
    (44, 27, [('A', 0, 'Ratios and prices'), ('B', 0, 'Months to sell, average prices, vacancy rates and similar ratios require correct weighting/recomputation; do not add them or simple-average indiscriminately.')]),
    (45, 27, [('A', 0, 'Budget bands'), ('B', 0, 'Budget buckets may overlap or differ by publisher or year. Segment totals should not be assumed additive to the whole without a verified mapping.')]),
    (46, 27, [('A', 0, 'Missing data'), ('B', 0, 'Blanks indicate missing/not applicable/undocumented information, not zero; absence of a row does not prove no market activity.')]),
    (47, 27, [('A', 0, 'Time aggregation'), ('B', 0, 'Do not sum half-yearly and quarterly observations together with annual totals; use one frequency and an explicit consistent calendar convention.')]),
    (48, 33, [('A', 0, 'Data quality'), ('B', 0, 'Previous audit identified flagged source reconciliation checks and publisher disagreements. The consolidated workbook has not eliminated source-level ambiguities.')]),
    (49, 27, [('A', 0, 'Research use'), ('B', 0, 'Before investment decisions or external publication, confirm material facts against primary publisher releases and regulatory/official sources.')]),
    (51, 25, [('A', 1, '05  MAINTENANCE & CHANGE CONTROL')]),
    (52, 27, [('A', 0, 'Add new observations'), ('B', 0, 'Append observations to the appropriate sector tab, keeping the same 22-column schema and source/method/quality annotations.')]),
    (53, 27, [('A', 0, 'Deduplication'), ('B', 0, 'Check column V (Record key) alongside geography + frequency + period + metric + segment + publisher/method.')]),
    (54, 27, [('A', 0, 'Revisions'), ('B', 0, 'Retain the source version/report date when revising historical series; publishers may restate earlier figures.')]),
    (55, 27, [('A', 0, 'Workbook design'), ('B', 0, 'Four tabs in total: README plus three master databases. README contains guidance only; databases retain the pre-existing source records.')]),
    (57, 34, [('A', 0, '06  RECORD ID TAXONOMY & EXAMPLES')]),
    (58, 43, [('A', 0, 'Delimiter'), ('B', 0, 'Most identifiers use | (vertical bar). Parse components by record family, NOT by a fixed universal number/order of fields. City names, source categories and segments can themselves contain spaces or punctuation.')]),
    (59, 42, [('A', 0, 'M | merged/modelled'), ('B', 0, 'Format: M|Geography|Metric|Frequency|Period  (sometimes includes additional segment fields). Example: M|NCR|Launches|Annual|2017. M identifies merged series, not original publisher data.')]),
    (60, 42, [('A', 0, 'KF | Knight Frank'), ('B', 0, 'Format varies by dataset. Example residential: KF|R|Sales|Ahmedabad|<5 mn|H2 2018|COUNT. KF identifies publisher-sourced Knight Frank segment/band records; R=Residential.')]),
    (61, 42, [('A', 0, 'ANR | ANAROCK'), ('B', 0, 'Format varies by dataset. Example residential: ANR|R|Launches|Bengaluru|Affordable (<40L)|2017|COUNT; office: ANR|India (Top 7)|ANAROCK sector|BFSI|FY18|OCC.')]),
    (62, 44, [('A', 0, 'SOURCE | supplement'), ('B', 0, 'Format: SOURCE|Publisher|Period|Geography|Metric|Segment. Example: SOURCE|ANAROCK|2018|NCR|Launches YoY change|All. Supplementary publisher metrics, not merged canonical figures.')]),
    (63, 44, [('A', 0, 'Macro | metric-first'), ('B', 0, 'Format: Metric|Geography|Period (NO single-letter source prefix). Example: Policy repo rate (month-end)|India|2017-01 or Real GDP growth|India|FY2017-18.')]),
    (64, 42, [('A', 0, 'Record ID vs Record key'), ('B', 0, 'Column A = Record ID; Column V = Record key. In this release the keys generally match. Neither is guaranteed stable across data rebuilds or methodological redefinitions.')]),
    (65, 44, [('A', 0, 'Why ID is not fully normalized'), ('B', 0, 'Record ID fields have different layouts by family; do not use fixed-position splitting across all tabs. Use columns B–I, O, and D–F for robust grouping, joins and period parsing.')]),
    (66, 44, [('A', 0, 'COUNT / OCC / R'), ('B', 0, 'COUNT usually denotes a residential count observation; OCC indicates office occupier segmentation; R indicates residential publisher-series scope. These are family-specific ID suffixes/tokens, not universal value classifications.')]),
    (67, 44, [('A', 0, 'Uniqueness'), ('B', 0, 'Do not assume matching text across sector tabs identifies a duplicate: the table context matters. For joins, include dataset, metric, geographic scope, frequency, period and segment; check column V.')]),
    (69, 34, [('A', 0, '07  COLUMN N: WHAT IS MODELLED CONSENSUS?')]),
    (70, 48, [('A', 0, 'Definition'), ('B', 0, 'MODELLED CONSENSUS in N means Column L is an analytical estimate constructed or adjusted using one or more publisher series. It is NOT a verbatim observation, verified market truth, nor necessarily a two-publisher average.')]),
    (71, 44, [('A', 0, 'Simple-average example'), ('B', 0, 'Residential: NCR / Launches / Annual / 2017: Knight Frank Q=11,726; ANAROCK R=22,230; L=16,978 = (11,726 + 22,230)/2. P says Both publishers (average).')]),
    (72, 52, [('A', 0, 'Other model methods'), ('B', 0, 'P can say Knight Frank, scaled to consensus; ANAROCK, scaled to consensus; Consensus level, Knight Frank growth; Derived to add up; sum of merged cities; stock-weighted average; etc. Each has different assumptions.')]),
    (73, 45, [('A', 0, 'Publisher comparison'), ('B', 0, 'When Q and R exist, review both, and source provenance S/T, before treating L as representative. Publishers may differ in geography, universe, definitions, revisions or dates.')]),
    (74, 48, [('A', 0, 'When only Q is populated'), ('B', 0, 'A row can still say MODELLED CONSENSUS if one publisher observation was rescaled or transformed; e.g. NCR Annual Launches 2015 has Q=63,458, L approximately 103,981.63 and P says Knight Frank, scaled to consensus.')]),
    (75, 45, [('A', 0, 'Unusual precision'), ('B', 0, 'Modelled launches/sales counts can have decimal fractions because model arithmetic was not integer-rounded. These are estimates, not literal fractional apartments; round only for presentation with disclosed rules.')]),
    (76, 52, [('A', 0, 'Other classifications'), ('B', 0, 'SOURCE REPORTED: official/source observation (macro). PUBLISHER-SOURCED: unmerged publisher number. PUBLISHER BAND / SEGMENT: publisher-specific categories. PUBLISHER BAND / DERIVED: counts inferred using published shares. PUBLISHER SUPPLEMENT: extra source statistic.')]),
    (77, 48, [('A', 0, 'Recommended reporting rule'), ('B', 0, 'For source-traceable reporting, prefer SOURCE REPORTED or PUBLISHER-SOURCED with unchanged definitions. Use MODELLED CONSENSUS only when methodology is appropriate and disclosed; report uncertainty when source values diverge.')]),
    (78, 44, [('A', 0, 'Value / classification / method'), ('B', 0, 'Always interpret L (value) jointly with N (classification), O (publisher), P (calculation), Q–R (inputs), S–T (source references), and U (caveat). An N label alone cannot certify accuracy.')]),
]
README_MERGES = ['A1:B1', 'A4:B4', 'A11:B11', 'A19:B19', 'A40:B40', 'A51:B51']
README_COUNT_ROWS = {6: 'Residential_DB', 7: 'Office_DB', 8: 'Macro_DB'}


def readme_rows(counts):
    rows = []
    for r, ht, cells in README_ROWS:
        cells = [list(c) for c in cells]
        if r in README_COUNT_ROWS:
            for c in cells:
                if c[0] == 'B':
                    c[2] = re.sub(r'^[\d,]+ records', f'{counts[README_COUNT_ROWS[r]]:,} records', c[2])
        rows.append((r, ht, cells))
    return rows


def readme_sheet_xml(counts):
    last = max(r for r, _, _ in README_ROWS)
    parts = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
             '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">',
             f'<dimension ref="A1:B{last}"/><sheetViews><sheetView workbookViewId="0" showGridLines="0"/></sheetViews>',
             '<cols><col min="1" max="1" width="37" customWidth="1"/><col min="2" max="2" width="118" customWidth="1"/></cols><sheetData>']
    for r, ht, cells in readme_rows(counts):
        parts.append(f'<row r="{r}" ht="{ht}" customHeight="1">')
        for col, style, text in cells:
            parts.append(f'<c r="{col}{r}" t="inlineStr" s="{style}"><is>{_t(text)}</is></c>')
        parts.append('</row>')
    parts.append(f'</sheetData><mergeCells count="{len(README_MERGES)}">')
    parts += [f'<mergeCell ref="{m}"/>' for m in README_MERGES]
    parts.append('</mergeCells></worksheet>')
    return ''.join(parts)


STYLES = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
          '<fonts count="2"><font><sz val="10"/><name val="Aptos"/></font><font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Aptos"/></font></fonts>'
          '<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'
          '<fill><patternFill patternType="solid"><fgColor rgb="FF17365D"/><bgColor indexed="64"/></patternFill></fill></fills>'
          '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
          '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
          '<cellXfs count="3"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
          '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFill="1" applyFont="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>'
          '<xf numFmtId="4" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/></cellXfs>'
          '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>')


def core_xml(src_name, meta):
    built = meta.get('built_at') or '1980-01-01T00:00:00Z'
    desc = f'Built by scripts/build_master.py {BUILDER_VERSION} from {src_name} ({meta.get("version") or "unversioned"}, built {built})'
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
            'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
            '<dc:title>India Real Estate Intelligence - master databases</dc:title>'
            f'<dc:description>{_esc(desc)}</dc:description>'
            f'<dcterms:modified xsi:type="dcterms:W3CDTF">{_esc(built)}</dcterms:modified>'
            '</cp:coreProperties>')


def workbook_bytes(sheets, src_name, meta):
    counts = {s: len(sheets[s]) for s in DATA_SHEETS}
    parts = OrderedDict()
    parts['[Content_Types].xml'] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        + ''.join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for i in range(1, 5))
        + '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/></Types>')
    parts['_rels/.rels'] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/></Relationships>')
    parts['docProps/core.xml'] = core_xml(src_name, meta)
    parts['xl/workbook.xml'] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><bookViews><workbookView/></bookViews><sheets>'
        '<sheet name="Residential_DB" sheetId="1" r:id="rId1"/><sheet name="Office_DB" sheetId="2" r:id="rId2"/>'
        '<sheet name="Macro_DB" sheetId="3" r:id="rId3"/><sheet name="README" sheetId="4" r:id="rId5"/></sheets></workbook>')
    parts['xl/_rels/workbook.xml.rels'] = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + ''.join(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in (1, 2, 3))
        + '<Relationship Id="rId4" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        '<Relationship Id="rId5" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet4.xml"/></Relationships>')
    parts['xl/styles.xml'] = STYLES
    for i, s in enumerate(DATA_SHEETS, start=1):
        parts[f'xl/worksheets/sheet{i}.xml'] = data_sheet_xml(sheets[s])
    parts['xl/worksheets/sheet4.xml'] = readme_sheet_xml(counts)
    import io
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, body in parts.items():
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))  # fixed: same input -> same bytes
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, body.encode('utf-8'))
    return buf.getvalue()


# --------------------------------------------------------------------------------------------- comparing

def read_master(path):
    """{sheet: OrderedDict(record_id -> row)} plus the README cells, from an existing master.xlsx."""
    book = Workbook(path)
    out = {}
    for s in DATA_SHEETS:
        if s not in book.sheets:
            raise BuildError(f'{Path(path).name}: sheet {s} missing')
        cells = book.cells(s)
        rows = OrderedDict()
        for rn in sorted(cells):
            if rn == 1:
                continue
            d = {COLS[c - 1]: v for c, v in cells[rn].items() if c <= len(COLS)}
            if not d:
                continue
            rows[d.get('A', ('s', f'<row {rn}>'))[1]] = d
        out[s] = rows
    out['README'] = book.cells('README') if 'README' in book.sheets else {}
    return out


def diff(old, new_sheets, new_readme):
    report = OrderedDict()
    same = True
    for s in DATA_SHEETS:
        o = old.get(s, OrderedDict())
        n = OrderedDict((r['A'][1], r) for r in new_sheets[s])
        added = [k for k in n if k not in o]
        removed = [k for k in o if k not in n]
        changed = Counter()
        changed_ids = []
        for k in n:
            if k in o and n[k] != o[k]:
                cols = sorted(set(n[k]) | set(o[k]))
                for c in cols:
                    if n[k].get(c) != o[k].get(c):
                        changed[c] += 1
                changed_ids.append(k)
        order_same = [k for k in n if k in o] == [k for k in o if k in n]
        report[s] = {'old': len(o), 'new': len(n), 'added': len(added), 'removed': len(removed),
                     'changed': len(changed_ids), 'changed_columns': dict(changed), 'order_unchanged': order_same,
                     'added_sample': added[:5], 'removed_sample': removed[:5], 'changed_sample': changed_ids[:5]}
        if added or removed or changed_ids or not order_same:
            same = False
    old_readme = {(r, c): v[1] for r, cs in old.get('README', {}).items() for c, v in cs.items()}
    new_r = {(r, _colnum(col)): text for r, ht, cells in new_readme for col, _, text in cells}
    report['README'] = {'same': old_readme == new_r}
    if old_readme != new_r:
        same = False
    return same, report


def check_master_file(path):
    """Validate an existing master.xlsx with the same checks a build gets. Returns (Problems, counts)."""
    old = read_master(path)
    sheets = {s: list(old[s].values()) for s in DATA_SHEETS}
    probs = Problems()
    validate_sheets(sheets, probs)
    counts = {s: len(sheets[s]) for s in DATA_SHEETS}
    counts['total'] = sum(counts.values())
    return probs, counts


# --------------------------------------------------------------------------------------------- loader check

def loader_check(path):
    """Run the dashboard's own loader (lib/parser_base.py) on the built file."""
    sys.path.insert(0, str(ROOT))
    try:
        from lib.parser_base import rows_from_xlsx
    except Exception as e:  # pragma: no cover - the project always ships lib/
        raise BuildError(f'cannot import lib/parser_base.py to check the result: {e}')
    rows, validation = rows_from_xlsx(str(path))
    return rows, validation


# --------------------------------------------------------------------------------------------- git

def git(*args):
    r = subprocess.run(['git', *args], cwd=str(ROOT), text=True, capture_output=True)
    if r.returncode:
        raise BuildError('git ' + ' '.join(args) + ': ' + (r.stderr.strip() or r.stdout.strip()))
    return r.stdout.strip()


# --------------------------------------------------------------------------------------------- main

def atomic_write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix='.' + path.name + '.', suffix='.tmp')
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, str(path))
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def sync_state(src_path):
    """What the other dashboard (REPORTS/IREI_dashboard_sync) last synced, for an in-step report."""
    st = Path(src_path).parent / 'IREI_dashboard_sync' / 'state.json'
    if not st.is_file():
        return None
    try:
        s = json.loads(st.read_text())
    except (OSError, ValueError):
        return {'state_file': str(st), 'readable': False}
    return {'state_file': str(st), 'file': s.get('file'), 'built_at': s.get('built_at'), 'synced_at': s.get('synced_at'),
            'same_workbook': s.get('file') == Path(src_path).name}


def main(argv=None):
    ap = argparse.ArgumentParser(description='Build data/master.xlsx from the research database workbook (v2.3+).')
    ap.add_argument('--source', type=Path, help='database workbook to build from (default: newest in --reports)')
    ap.add_argument('--reports', type=Path, default=DEFAULT_REPORTS, help=f'REPORTS folder (default {DEFAULT_REPORTS})')
    ap.add_argument('--out', type=Path, default=DEFAULT_OUT, help='master workbook to write (default data/master.xlsx)')
    ap.add_argument('--manifest', type=Path, default=None, help='manifest to write (default: next to --out)')
    ap.add_argument('--dry-run', action='store_true', help='build and validate, report the difference, write nothing')
    ap.add_argument('--check', action='store_true', help='exit 2 if --out differs from what the source builds')
    ap.add_argument('--allow-shrink', action='store_true', help='accept a build that removes rows from the current master')
    ap.add_argument('--force', action='store_true', help='write even if unchanged, or if the source is older than the last build')
    ap.add_argument('--publish', action='store_true', help='git commit and push data/master.xlsx and the manifest')
    ap.add_argument('--json', action='store_true', help='print the result as JSON')
    a = ap.parse_args(argv)
    manifest_path = (a.manifest or (a.out.parent / 'master_manifest.json')).expanduser().resolve()
    log = (lambda *x: print(*x, file=sys.stderr, flush=True)) if a.json else (lambda *x: print(*x, flush=True))

    src = a.source.expanduser().resolve() if a.source else None
    skipped = []
    if src is None:
        src, skipped = find_source(a.reports.expanduser())
    if not src.is_file():
        raise BuildError(f'source workbook not found: {src}')
    log(f'Source: {src}')
    for s in skipped:
        log(f'  skipped {s}')
    book = Workbook(src)
    meta = db_meta(book)
    log(f'  database {meta.get("version", "?")}, built {meta.get("built_at", "?")}, {meta.get("rows_merged", "?")} merged figures')

    probs = Problems()
    sheets, fam, src_counts = build_rows(book, meta, probs)
    if meta.get('rows_merged') and str(src_counts['merged']) != str(meta.get('rows_merged')).split('.')[0]:
        probs.error(f'DB_Meta says {meta["rows_merged"]} merged figures but MRG_Long has {src_counts["merged"]}')
    validate(sheets, fam, src_counts, probs)
    for w in probs.warnings[:20]:
        log('WARNING: ' + w)
    if probs.errors:
        for e in probs.errors[:40]:
            log('ERROR: ' + e)
        if len(probs.errors) > 40:
            log(f'... and {len(probs.errors) - 40} more')
        raise BuildError(f'{len(probs.errors)} problem(s) in the source; nothing written')

    data = workbook_bytes(sheets, src.name, meta)
    counts = {s: len(sheets[s]) for s in DATA_SHEETS}
    counts['total'] = sum(counts[s] for s in DATA_SHEETS)

    # the dashboard's own loader must accept it
    with tempfile.TemporaryDirectory() as td:
        probe = Path(td) / 'master.xlsx'
        probe.write_bytes(data)
        loaded, validation = loader_check(probe)
        rebuilt = read_master(probe)
    if validation['status'] != 'PASS' or len(loaded) != counts['total']:
        raise BuildError(f'the dashboard loader rejected the build: {validation["status"]}, {validation.get("counts")}, '
                         f'{len(loaded)} of {counts["total"]} rows')
    for s in DATA_SHEETS:  # what was written is what was built
        if [r['A'][1] for r in sheets[s]] != list(rebuilt[s]):
            raise BuildError(f'{s}: re-read rows differ from the rows built')

    out = a.out.expanduser().resolve()
    old = read_master(out) if out.is_file() else None
    same, report = diff(old, sheets, readme_rows(counts)) if old else (False, None)
    prev = None
    if manifest_path.is_file():
        try:
            prev = json.loads(manifest_path.read_text())
        except ValueError:
            prev = None

    result = OrderedDict(
        ok=True, source=src.name, database_version=meta.get('version'), database_built_at=meta.get('built_at'),
        out=str(out), records=counts, families=dict(fam), in_step=same, diff=report,
        warnings=probs.warnings, other_dashboard=sync_state(src))

    if report:
        for s in DATA_SHEETS:
            r = report[s]
            log(f'  {s}: {r["old"]:,} -> {r["new"]:,} rows (+{r["added"]} added, -{r["removed"]} removed, {r["changed"]} changed'
                + (f'; columns {r["changed_columns"]}' if r['changed_columns'] else '') + ')')
        if not report['README']['same']:
            log('  README text changes (record counts)')
    sd = result['other_dashboard']
    if sd:
        log(f'  IREI dashboard sync last sent {sd.get("file")} (built {sd.get("built_at")})'
            + ('' if sd.get('same_workbook') else '  <-- a DIFFERENT workbook: run the IREI dashboard sync too'))

    if a.check:
        manifest_ok = bool(prev) and prev.get('output', {}).get('sha256') == (sha256_file(out) if out.is_file() else None)
        result['manifest_matches_file'] = manifest_ok
        if a.json:
            print(json.dumps(result, indent=1, default=str))
        if same:
            log('IN STEP: data/master.xlsx is exactly what ' + src.name + ' builds.'
                + ('' if manifest_ok else ' (manifest missing or stale: run the build once to refresh it)'))
            return 0
        log('OUT OF STEP: data/master.xlsx differs from what ' + src.name + ' builds. Run scripts/build_master.py.')
        return 2

    # guards
    if old and not a.allow_shrink:
        drops = [(s, report[s]['removed'], report[s]['old']) for s in DATA_SHEETS if report[s]['removed']]
        big = [(s, rm, o) for s, rm, o in drops if rm > max(5, 0.01 * o)]
        if big:
            raise BuildError('the new build removes rows: ' + '; '.join(f'{s} -{rm:,} of {o:,}' for s, rm, o in big)
                             + ' (e.g. ' + ', '.join(report[big[0][0]]['removed_sample'][:3]) + '). '
                             'Check the source; rerun with --allow-shrink if this is intended.')
        for s, rm, o in drops:
            log(f'  note: {s} loses {rm} row(s), e.g. {report[s]["removed_sample"][:3]}')
    if prev and not a.force:
        pb = (prev.get('source') or {}).get('database_built_at')
        if pb and meta.get('built_at') and meta['built_at'] < pb:
            raise BuildError(f'{src.name} (built {meta["built_at"]}) is older than the workbook behind the current master '
                             f'({prev["source"].get("file")}, built {pb}); rerun with --force to go back')

    manifest = OrderedDict(
        schema=1, builder='scripts/build_master.py', builder_version=BUILDER_VERSION,
        source=OrderedDict(file=src.name, sha256=sha256_file(src), bytes=src.stat().st_size,
                           database_version=meta.get('version'), database_built_at=meta.get('built_at'),
                           tables={k: meta.get(f'table:{k}') for k in ('merged', 'bands', 'occupier', 'macro')},
                           panel_sheet=PANEL_SHEET, source_rows=src_counts),
        output=OrderedDict(file=os.path.relpath(str(out), str(ROOT)) if str(out).startswith(str(ROOT)) else str(out),
                           sha256=None, bytes=None),
        records=counts, families=OrderedDict(sorted(fam.items())))

    if a.dry_run:
        log('DRY RUN: nothing written.' + (' The current master is already in step.' if same else ''))
        if a.json:
            print(json.dumps(result, indent=1, default=str))
        return 0

    wrote = False
    if same and not a.force:
        log('No change: data/master.xlsx already matches the source (left untouched, so its version hash is unchanged).')
        file_sha = sha256_file(out)
        manifest['output']['sha256'], manifest['output']['bytes'] = file_sha, out.stat().st_size
    else:
        atomic_write(out, data)
        wrote = True
        loaded2, validation2 = loader_check(out)
        if validation2['status'] != 'PASS' or len(loaded2) != counts['total']:
            raise BuildError('written file failed the loader check')  # pragma: no cover
        manifest['output']['sha256'], manifest['output']['bytes'] = hashlib.sha256(data).hexdigest(), len(data)
        log(f'Wrote {out} ({len(data):,} bytes, {counts["total"]:,} records).')
    new_manifest = json.dumps(manifest, indent=1) + '\n'
    if not manifest_path.is_file() or manifest_path.read_text() != new_manifest:
        atomic_write(manifest_path, new_manifest.encode('utf-8'))
        log(f'Wrote {manifest_path}.')
    result['wrote_master'] = wrote
    result['manifest'] = str(manifest_path)

    if a.publish:
        paths = [os.path.relpath(str(out), str(ROOT)), os.path.relpath(str(manifest_path), str(ROOT))]
        if git('status', '--porcelain', '--', *paths) == '':
            log('Nothing to commit.')
        else:
            git('add', '--', *paths)
            msg = (f'Data refresh: {src.name} ({meta.get("version")}, built {meta.get("built_at")}), '
                   f'{counts["total"]:,} records')
            git('commit', '-m', msg, '--', *paths)
            git('push')
            log('Committed and pushed; Vercel deploys main if the repository is connected.')
            result['published'] = True
    elif wrote:
        log('Next: run the tests, then commit data/master.xlsx and data/master_manifest.json (or rerun with --publish).')
    if a.json:
        print(json.dumps(result, indent=1, default=str))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except BuildError as e:
        print('BUILD FAILED: ' + str(e), file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception:  # an unexpected failure must still fail loudly, with the detail needed to fix it
        import traceback
        traceback.print_exc()
        print('BUILD FAILED: unexpected error (details above); nothing was replaced', file=sys.stderr)
        sys.exit(1)
