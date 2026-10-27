"""Excel OOXML parsing and structural validation utilities.
Excel source: set EXCEL_PATH to a locally synced .xlsx path (OneDrive/SharePoint sync,
volume mount, or manually uploaded file). An HTTP service cannot poll your laptop file.
"""
import os,sys,json,time,hashlib,zipfile,tempfile,threading,re,html,datetime
import xml.etree.ElementTree as ET
from collections import Counter,defaultdict
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from pathlib import Path

BASE=Path(__file__).resolve().parent
EXCEL=Path(os.environ.get('EXCEL_PATH', str(BASE/'data/master.xlsx')))
PORT=int(os.environ.get('PORT','8000'))
KEY=os.environ.get('ADMIN_TOKEN','')
MAX_UPLOAD=30*1024*1024
N='{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
LETTERS='ABCDEFGHIJKLMNOPQRSTUV'
SECTORS=['Residential','Office','Macro']
cache={'stamp':None,'hash':None,'rows':[],'validation':{},'updated':None,'error':None}
lock=threading.RLock()

def rows_from_xlsx(path):
    allrows=[]; issues=[]; sections={}; ids=defaultdict(set); keys=defaultdict(set)
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None: raise ValueError('Corrupt Excel ZIP entry')
        wb=ET.fromstring(z.read('xl/workbook.xml'))
        sheet_names=[s.attrib['name'] for s in wb.find(N+'sheets')]
        if any(s not in sheet_names for s in ['Residential_DB','Office_DB','Macro_DB']):raise ValueError('Expected Residential_DB, Office_DB and Macro_DB tabs')
        rel=ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))
        mapping={r.attrib['Id']:r.attrib['Target'] for r in rel}
        shared=[]
        if 'xl/sharedStrings.xml' in z.namelist():
            ss=ET.fromstring(z.read('xl/sharedStrings.xml'))
            shared=[''.join(t.text or '' for t in si.iter(N+'t')) for si in ss]
        for sector in SECTORS:
            name=sector+'_DB'
            sheet=next(s for s in wb.find(N+'sheets') if s.attrib['name']==name)
            target=mapping[sheet.attrib['{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id']].lstrip('/')
            if not target.startswith('xl/'):target='xl/'+target
            root=ET.fromstring(z.read(target))
            hdr=None; count=0
            for row in root.find(N+'sheetData'):
                d={}
                for cell in row:
                    if not cell.tag.endswith('c'):continue
                    ref=cell.attrib.get('r',''); letter=re.match(r'[A-Z]+',ref)
                    if not letter:continue
                    col=letter.group(); typ=cell.attrib.get('t')
                    v=cell.find(N+'v')
                    if typ=='inlineStr':
                        inl=cell.find(N+'is'); val=''.join(t.text or '' for t in inl.iter(N+'t')) if inl is not None else ''
                    elif typ=='s' and v is not None:val=shared[int(v.text)]
                    elif v is not None:val=v.text
                    else:val=''
                    d[col]=val
                if hdr is None:hdr=d;continue
                if not d.get('G') and not d.get('L'):continue
                if not d.get('L'): issues.append({'severity':'ERROR','sector':sector,'row':row.attrib.get('r'),'issue':'Missing numeric value'});continue
                try: value=float(d['L'])
                except (ValueError,TypeError): issues.append({'severity':'ERROR','sector':sector,'row':row.attrib.get('r'),'issue':'Non-numeric value'});continue
                if not (-1e15<value<1e15): issues.append({'severity':'ERROR','sector':sector,'row':row.attrib.get('r'),'issue':'Out-of-range value'});continue
                d['L']=value;d['sector']=sector
                d['row_number']=int(row.attrib.get('r','0'))
                d['source_file']=name
                if not d.get('A'):issues.append({'severity':'ERROR','sector':sector,'row':d['row_number'],'issue':'Missing record ID'})
                if d.get('A') in ids[sector]:issues.append({'severity':'ERROR','sector':sector,'row':d['row_number'],'issue':'Duplicate record ID'})
                ids[sector].add(d.get('A'))
                if not d.get('B') or not d.get('D') or not d.get('E') or not d.get('G'):issues.append({'severity':'ERROR','sector':sector,'row':d['row_number'],'issue':'Missing geographic/period/metric field'})
                if d.get('V') in keys[sector]:issues.append({'severity':'WARNING','sector':sector,'row':d['row_number'],'issue':'Repeated record key'})
                keys[sector].add(d.get('V'))
                if d.get('N')=='MODELLED CONSENSUS' and not d.get('P'):issues.append({'severity':'WARNING','sector':sector,'row':d['row_number'],'issue':'Modelled figure without method'})
                allrows.append(d);count+=1
            sections[sector]={'rows':count,'metrics':len(set(r['G'] for r in allrows if r['sector']==sector))}
    if len(allrows)<1:raise ValueError('Empty master database')
    counter=Counter(x['severity'] for x in issues)
    validation={'status':'PASS' if counter['ERROR']==0 else 'FAIL','counts':dict(counter),'issues':issues[:300],'total_issues':len(issues),'sector_summary':sections,'record_count':len(allrows),'checked_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'checks':['xlsx integrity','required sheets','numeric values','required fields','record ID uniqueness','record key repetition','method documentation']}
    return allrows,validation

def refresh(force=False):
    with lock:
        try:
            st=EXCEL.stat(); stamp=(st.st_mtime_ns,st.st_size)
            if not force and cache['stamp']==stamp:return
            rows,checks=rows_from_xlsx(EXCEL)
            if checks['status']=='FAIL':
                cache['error']='Validation failed; last valid snapshot retained'
                cache['validation_attempt']=checks
                return
            digest=hashlib.sha256(EXCEL.read_bytes()).hexdigest()
            cache.update(stamp=stamp,hash=digest,rows=rows,validation=checks,updated=datetime.datetime.now(datetime.timezone.utc).isoformat(),error=None)
        except Exception as e:
            cache['error']=f'{type(e).__name__}: {e}'
            if not cache['rows']:raise

