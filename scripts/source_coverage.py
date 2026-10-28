"""Rebuild the source-coverage matrix from the deployed master.xlsx; no assumed data."""
import sys,csv,collections,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'lib'))
from parser_base import rows_from_xlsx
root=Path(__file__).resolve().parents[1]
rows,check=rows_from_xlsx(root/'data/master.xlsx')
metrics={'Office':['Gross leasing','Completions','Net absorption','Vacancy','Average rent','Office stock'], 'Residential':['Launches by budget band','Sales by budget band','Unsold inventory by budget band','Launches budget share','Sales budget share','Unsold inventory budget share']}
geos=['India (Top 7)','India (Top 8)','NCR','Mumbai/MMR','Bengaluru','Pune','Hyderabad','Chennai','Kolkata','Ahmedabad']
def key(s):
 m=re.match(r'^(Q|H)(\d) (\d{4})$',s)
 return int(m[3])*10+int(m[2]) if m else int(s)*10 if re.match(r'^20\d\d$',s) else 0
out=root/'DATA_COVERAGE_REPORT.csv'
with out.open('w',newline='',encoding='utf8') as f:
 w=csv.writer(f);w.writerow(['Sector','Geography','Metric','Frequency','Record count','Distinct periods','Earliest period','Latest period','Gaps between first/latest','Availability note'])
 for sector,ms in metrics.items():
  for geo in geos:
   for m in ms:
    for freq in ['Annual','Half-yearly','Quarterly']:
     r=[x for x in rows if x['sector']==sector and x['B']==geo and x['G']==m and x['D']==freq]
     periods=sorted({x['E'] for x in r if key(x['E'])},key=key)
     if periods:
      p0,p1=periods[0],periods[-1]
      valid=set(periods);y0=int(re.search(r'20\d\d',p0).group());y1=int(re.search(r'20\d\d',p1).group())
      wanted=[str(y) if freq=='Annual' else f'{"H" if freq=="Half-yearly" else "Q"}{n} {y}' for y in range(y0,y1+1) for n in range(1,(1 if freq=='Annual' else 2 if freq=='Half-yearly' else 4)+1)] if freq!='Annual' else [str(y) for y in range(y0,y1+1)]
      gaps=sum(1 for p in wanted if key(p0)<=key(p)<=key(p1) and p not in valid)
     else:p0=p1='';gaps=0
     note='No underlying observations' if not r else ('Missing intervening calendar periods' if gaps else 'Continuous period coverage within reported window')
     w.writerow([sector,geo,m,freq,len(r),len(periods),p0,p1,gaps,note])
print('PASS: coverage report saved',out)
