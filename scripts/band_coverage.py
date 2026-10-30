"""Rebuild SOURCE_COVERAGE_MATRIX.csv and DERIVED_ANNUAL_BAND_SALES.csv from data/master.xlsx (no assumed data).

SOURCE_COVERAGE_MATRIX.csv: for every geography x price-band measure x frequency, which periods the master holds,
which calendar periods 2017-2026 are missing, and the years where H1 + H2 band sales can be added up.
DERIVED_ANNUAL_BAND_SALES.csv: those H1 + H2 sums (same publisher, geography, band and unit), as the dashboard builds them.

usage: python3 scripts/band_coverage.py [master.xlsx] [out_dir]
"""
import csv
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lib.parser_base import rows_from_xlsx  # noqa: E402

METRICS = ['Launches by budget band', 'Sales by budget band', 'Unsold inventory by budget band']
FREQS = ['Annual', 'Half-yearly', 'Quarterly']
YEARS = range(2017, 2027)
# the geographies the matrix has always listed; any other geography with band records at these frequencies is added
GEOS = ['Ahmedabad', 'Bengaluru', 'Chennai', 'Hyderabad', 'India (Top 7)', 'India (Top 8)', 'Kolkata', 'Mumbai/MMR', 'NCR',
        'NCR - Gurgaon', 'NCR - Noida + Greater Noida', 'NCR - Rest of NCR', 'Pune']


def pkey(p):
    m = re.match(r'^([HQ])([1-4]) (\d{4})$', str(p))
    return (int(m.group(3)), int(m.group(2))) if m else (int(p), 0) if re.match(r'^\d{4}$', str(p)) else (0, 0)


def expected(freq):
    if freq == 'Annual':
        return [str(y) for y in YEARS]
    n, t = (2, 'H') if freq == 'Half-yearly' else (4, 'Q')
    return [f'{t}{i} {y}' for y in YEARS for i in range(1, n + 1)]


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def derived_annual_sales(rows):
    """H1 + H2 of the same publisher, geography, band bounds, unit and segment - exactly one of each half."""
    by = defaultdict(lambda: {'1': [], '2': []})
    for r in rows:
        if r['sector'] != 'Residential' or r.get('G') != 'Sales by budget band' or r.get('D') != 'Half-yearly' \
                or r.get('H') != 'Budget / ticket-size' or r.get('M') != 'units':
            continue
        m = re.match(r'^H([12]) (20\d\d)$', str(r.get('E')))
        if not m:
            continue
        by[(r['B'], m.group(2), r.get('J', ''), r.get('K', ''), r.get('O', ''), r['M'], r.get('I', ''))][m.group(1)].append(r)
    out = []
    for (geo, year, lo, hi, pub, unit, seg), v in by.items():
        if len(v['1']) != 1 or len(v['2']) != 1:
            continue
        a, b = v['1'][0], v['2'][0]
        total = a['L'] + b['L']
        if total < 0:
            continue
        out.append(dict(geo=geo, year=year, seg=seg, lo=lo, hi=hi, pub=pub, unit=unit, total=total, a=a['A'], b=b['A']))
    out.sort(key=lambda d: (d['geo'], d['year']))  # stable: bands keep the order they have in the master
    return out


def main():
    master = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'data' / 'master.xlsx'
    out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT
    rows, check = rows_from_xlsx(str(master))
    if check['status'] != 'PASS':
        raise SystemExit('master workbook fails structural validation')
    derived = derived_annual_sales(rows)
    derived_years = defaultdict(set)
    for d in derived:
        derived_years[d['geo']].add(d['year'])
    geos = sorted(set(GEOS) | {r['B'] for r in rows if r['sector'] == 'Residential' and r.get('G') in METRICS and r.get('D') in FREQS})
    with open(out_dir / 'SOURCE_COVERAGE_MATRIX.csv', 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['Geography', 'Metric', 'Frequency', 'Source periods', 'First period', 'Last period', 'Available period count',
                    '2017-2026 expected periods', 'Missing calendar periods', 'H1 + H2 derived annual years', 'Source publishers', 'Comment'])
        for geo in geos:
            for metric in METRICS:
                for freq in FREQS:
                    rs = [r for r in rows if r['sector'] == 'Residential' and r['B'] == geo and r.get('G') == metric and r.get('D') == freq]
                    periods = sorted({r['E'] for r in rs}, key=pkey)
                    exp = expected(freq)
                    missing = [p for p in exp if p not in set(periods)]
                    dy = sorted(derived_years[geo]) if freq == 'Annual' and metric == 'Sales by budget band' else []
                    pubs = sorted({r.get('O', '') for r in rs if r.get('O')})
                    if not rs:
                        comment = 'NO SOURCE RECORDS AT REQUESTED FREQUENCY'
                    elif metric.startswith('Unsold'):
                        comment = 'YEAR-END INVENTORY SNAPSHOT: do not add stocks'
                    else:
                        comment = 'NO ANNUAL->QUARTER SPLIT'
                    w.writerow([geo, metric, freq, '; '.join(periods), periods[0] if periods else '', periods[-1] if periods else '',
                                len(periods), len(exp), '; '.join(missing), '; '.join(dy), '; '.join(pubs), comment])
    with open(out_dir / 'DERIVED_ANNUAL_BAND_SALES.csv', 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['Geography', 'Period', 'Segment', 'Band minimum INR lakh', 'Band maximum INR lakh', 'Publisher', 'Unit',
                    'Derived annual total', 'Component H1 record ID', 'Component H2 record ID', 'Method'])
        for d in derived:
            w.writerow([d['geo'], d['year'], d['seg'], d['lo'], d['hi'], d['pub'], d['unit'], repr(float(d['total'])), d['a'], d['b'],
                        'H1 + H2; source figures may be publisher/share-derived'])
    print(f'PASS: SOURCE_COVERAGE_MATRIX.csv ({len(geos) * 9} rows) and DERIVED_ANNUAL_BAND_SALES.csv ({len(derived)} rows) saved in {out_dir}')


if __name__ == '__main__':
    main()
