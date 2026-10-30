"""Rebuild SOURCE_COVERAGE_MATRIX.csv and DERIVED_ANNUAL_BAND_SALES.csv from data/master.xlsx (no assumed data).

From research database v2.6 the band layer is complete in the workbook (Method_Notes 27-33): every band, period and geography
of each publisher's band scheme has launches, sales, unsold stock and months to sell, labelled printed / derived / modelled.
The dashboard draws those rows and computes nothing.

SOURCE_COVERAGE_MATRIX.csv: for every band scheme x geography x price-band measure x frequency, the periods the master holds,
any period of the scheme's span that is missing (there should be none), and how many rows are printed, derived or modelled.
DERIVED_ANNUAL_BAND_SALES.csv: the annual sales-by-band rows of the master with how each was obtained (until v2.5 the
dashboard added H1 + H2 itself; the workbook now holds these rows).

usage: python3 scripts/band_coverage.py [master.xlsx] [out_dir]
"""
import csv
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lib.parser_base import rows_from_xlsx  # noqa: E402

METRICS = ['Launches by budget band', 'Sales by budget band', 'Unsold inventory by budget band', 'Months to sell by budget band']
FREQS = ['Annual', 'Half-yearly', 'Quarterly']
C7 = ['NCR', 'Mumbai/MMR', 'Bengaluru', 'Pune', 'Hyderabad', 'Chennai', 'Kolkata']
C8 = C7 + ['Ahmedabad']


def quarters(a, b):
    out, (q, y) = [], a
    while (y, q) <= (b[1], b[0]):
        out.append(f'Q{q} {y}')
        q, y = (q + 1, y) if q < 4 else (1, y + 1)
    return out


def halves(a, b):
    out, (h, y) = [], a
    while (y, h) <= (b[1], b[0]):
        out.append(f'H{h} {y}')
        h, y = (2, y) if h == 1 else (1, y + 1)
    return out


# band scheme: publisher, band edges (INR lakh), geographies, flow periods per frequency, opening stock date
SCHEMES = {
    'ANAROCK budget bands': dict(pub='ANAROCK', edges=[(0, 40), (40, 80), (80, 150), (150, 250), (250, None)], geos=C7 + ['India (Top 7)'],
                                 per={'Quarterly': quarters((1, 2018), (3, 2026)), 'Half-yearly': halves((1, 2018), (1, 2026)),
                                      'Annual': [str(y) for y in range(2018, 2026)]},
                                 stock0={'Quarterly': 'Q4 2017', 'Half-yearly': 'H2 2017', 'Annual': '2017'}),
    'Knight Frank ticket sizes': dict(pub='Knight Frank', edges=[(0, 50), (50, 100), (100, None)], geos=C8 + ['India (Top 8)', 'India (Top 7)'],
                                      per={'Half-yearly': halves((1, 2018), (1, 2026)), 'Annual': [str(y) for y in range(2018, 2026)]},
                                      stock0={'Half-yearly': 'H2 2017', 'Annual': '2017'}),
    'Knight Frank detailed ticket sizes': dict(pub='Knight Frank', edges=[(0, 50), (50, 100), (100, 200), (200, 500), (500, 1000), (1000, 2000),
                                                                         (2000, 5000), (5000, None)], geos=C8 + ['India (Top 8)', 'India (Top 7)'],
                                               per={'Half-yearly': halves((1, 2024), (1, 2026)), 'Annual': ['2024', '2025']},
                                               stock0={'Half-yearly': 'H2 2023', 'Annual': '2023'}),
}
ORIGIN = {'PUBLISHER BAND': 'printed', 'PUBLISHER BAND / DERIVED': 'printed', 'DERIVED BAND (IDENTITY)': 'derived',
          'MODELLED BAND ESTIMATE': 'modelled'}


def pkey(p):
    m = re.match(r'^([HQ])([1-4]) (\d{4})$', str(p))
    return (int(m.group(3)), int(m.group(2))) if m else (int(p), 0) if re.match(r'^\d{4}$', str(p)) else (0, 0)


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def edge(r):
    lo, hi = num(r.get('J')), num(r.get('K'))
    return (None if lo is None else int(lo) if lo == int(lo) else lo, None if hi is None else int(hi) if hi == int(hi) else hi)


def main():
    master = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'data' / 'master.xlsx'
    out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT
    rows, check = rows_from_xlsx(str(master))
    if check['status'] != 'PASS':
        raise SystemExit('master workbook fails structural validation')
    band = [r for r in rows if r['sector'] == 'Residential' and r.get('H') == 'Budget / ticket-size' and r.get('D') in FREQS]
    n_rows, missing_total = 0, 0
    with open(out_dir / 'SOURCE_COVERAGE_MATRIX.csv', 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['Band scheme', 'Geography', 'Metric', 'Frequency', 'Periods with every band', 'First period', 'Last period',
                    'Period count', 'Expected periods (scheme span)', 'Missing periods', 'Printed rows', 'Derived rows', 'Modelled rows',
                    'Comment'])
        for name, sc in SCHEMES.items():
            edges = set(sc['edges'])
            for geo in sc['geos']:
                for metric in METRICS:
                    for freq in FREQS:
                        if freq not in sc['per']:
                            continue
                        rs = [r for r in band if r['B'] == geo and r.get('G') == metric and r.get('D') == freq and r.get('O') == sc['pub']
                              and edge(r) in edges]
                        by = {}
                        for r in rs:
                            by.setdefault(r['E'], set()).add(edge(r))
                        full = sorted((p for p, s in by.items() if s == edges), key=pkey)
                        exp = ([sc['stock0'][freq]] if metric.startswith('Unsold') else []) + sc['per'][freq]
                        miss = [p for p in exp if p not in set(full)]
                        cnt = Counter(ORIGIN.get(r.get('N'), 'other') for r in rs if r['E'] in set(exp))
                        if metric.startswith('Months'):
                            comment = ('unsold stock / sales of the 12 months to that date x 12; a band that sold fewer than 30 units in '
                                       '12 months or would take over 240 months is left out (not meaningful)')
                            miss_txt = f'{sum(1 for p in exp for e in edges if e not in by.get(p, set()))} band-periods left out'
                        else:
                            missing_total += len(miss)
                            miss_txt = '; '.join(miss)
                            comment = ('stock at the period end: never added across periods' if metric.startswith('Unsold')
                                       else 'flows: half-years / years = their quarters (half-years) added')
                        w.writerow([name, geo, metric, freq, '; '.join(full), full[0] if full else '', full[-1] if full else '', len(full),
                                    len(exp), miss_txt, cnt['printed'], cnt['derived'], cnt['modelled'], comment])
                        n_rows += 1
    annual = sorted((r for r in band if r.get('G') == 'Sales by budget band' and r.get('D') == 'Annual'),
                    key=lambda r: (r.get('O', ''), r['B'], r['E'], num(r.get('J')) or 0))
    with open(out_dir / 'DERIVED_ANNUAL_BAND_SALES.csv', 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['Geography', 'Period', 'Segment', 'Band minimum INR lakh', 'Band maximum INR lakh', 'Publisher', 'Unit',
                    'Annual sales in the band', 'Origin', 'Classification', 'Method', 'Source / derivation', 'Record ID'])
        for r in annual:
            w.writerow([r['B'], r['E'], r.get('I', ''), r.get('J', ''), r.get('K', '') or '', r.get('O', ''), r.get('M', ''), repr(float(r['L'])),
                        ORIGIN.get(r.get('N'), 'other'), r.get('N', ''), r.get('P', ''), r.get('S', ''), r['A']])
    if missing_total:
        raise SystemExit(f'FAIL: {missing_total} flow / stock periods missing from a band scheme span (see SOURCE_COVERAGE_MATRIX.csv)')
    print(f'PASS: SOURCE_COVERAGE_MATRIX.csv ({n_rows} rows, no period missing) and DERIVED_ANNUAL_BAND_SALES.csv ({len(annual)} '
          f'annual sales-by-band rows) saved in {out_dir}')


if __name__ == '__main__':
    main()
