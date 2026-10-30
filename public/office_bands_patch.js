/* Office and Price Bands v4: source-faithful, calendar-aligned; Price Bands read the completed band layer of research database v2.6. */
(() => {
const esc=s=>safeTxt(String(s??''));
const CANON='India (Top 7)', TOP8='India (Top 8)';
const officeMetrics=['Gross leasing','Completions','Net absorption','Vacancy','Average rent'];
const colors=['#007f90','#59b7c0','#b49bdb','#d89a64','#6371b3','#9a9d54','#ab6089','#6ca689','#d56c61','#65686c'];
const periodKey=p=>{let m=String(p).match(/^(Q|H)([1-4]) (\d{4})$/);return m?Number(m[3])*10+Number(m[2]):Number(p)*10};
const periodParts=p=>{let m=String(p).match(/^(Q|H)([1-4]) (\d{4})$/);return m?{freq:m[1]==='Q'?'Quarterly':'Half-yearly',year:+m[3],idx:+m[2]}:{freq:'Annual',year:+p,idx:1}};
function timeline(freq,observed){let a=[...new Set(observed)].filter(x=>Number.isFinite(periodKey(x))).sort((x,y)=>periodKey(x)-periodKey(y));if(!a.length)return [];let start=periodParts(a[0]),end=periodParts(a.at(-1)),out=[];for(let y=start.year;y<=end.year;y++){for(let i=1;i<=(freq==='Quarterly'?4:freq==='Half-yearly'?2:1);i++){let p=freq==='Annual'?String(y):(freq==='Quarterly'?'Q':'H')+i+' '+y;if(periodKey(p)>=periodKey(a[0])&&periodKey(p)<=periodKey(a.at(-1)))out.push(p)}}return out}
let rowIdx=null;function rows(sector,geo,freq,metric,period){if(!rowIdx||rowIdx.ref!==DATA){const map=new Map();for(const r of DATA){const k=r.sector+'\u0001'+r.B+'\u0001'+r.D;let a=map.get(k);if(!a){a=[];map.set(k,a)}a.push(r)}rowIdx={ref:DATA,map}}const a=rowIdx.map.get(sector+'\u0001'+geo+'\u0001'+freq)||[];return a.filter(r=>(!metric||r.G===metric)&&(!period||r.E===period))}
function core(sector,geo,freq,metric,period){return rows(sector,geo,freq,metric,period).find(r=>(!r.H||r.H==='All')&&(!r.I||r.I==='All'))||null}
function fmtN(v,d=1){return v==null?'Not available':fmt(v,d)}
function label(r){return r?[`ID: ${r.A||'—'}`,`Publisher: ${r.O||'—'}`,`Classification: ${r.N||'—'}`,`Method: ${r.P||'—'}`,`Source: ${r.S||'—'}`,`Caveat: ${r.U||'—'}`].join('\n'):'No source record'}
function msg(t){return `<div class="placeholder">${esc(t)}</div>`}
function plotAxes(w,h,left,top,right,bottom,min,max,rightMin=null,rightMax=null){let inner=h-top-bottom,out='';for(let k=0;k<=4;k++){let y=top+inner*k/4;out+=`<line x1="${left}" y1="${y}" x2="${w-right}" y2="${y}" stroke="#d3dddf"/><text x="${left-6}" y="${y+3}" font-size="10" text-anchor="end" fill="#667">${fmt(max-(max-min)*k/4,1)}</text>`;if(rightMax!=null)out+=`<text x="${w-5}" y="${y+3}" font-size="10" text-anchor="end" fill="#667">${fmt(rightMax-(rightMax-rightMin)*k/4,1)}</text>`}return out}
function lineChart(series,frequency,unit){let observed=series.flatMap(q=>q.values.map(x=>x.period)),periods=timeline(frequency,observed);if(!periods.length)return msg('No observations for this geography/frequency.');let values=series.flatMap(q=>q.values.map(x=>x.v)).filter(Number.isFinite),high=Math.max(1,...values)*1.10,low=Math.min(0,...values);let w=1050,h=370,left=65,right=40,top=28,bottom=58,ph=h-top-bottom,dx=(w-left-right)/periods.length,s=plotAxes(w,h,left,top,right,bottom,low,high);for(let k=0;k<series.length;k++){let se=series[k],m=new Map(se.values.map(v=>[v.period,v])),run=[];const flush=()=>{if(run.length>1)s+=`<polyline fill="none" stroke-width="2.5" stroke="${se.color}" points="${run.join(' ')}"/>`;run=[]};periods.forEach((p,i)=>{let v=m.get(p);if(!v||!Number.isFinite(v.v)){flush();return}let x=left+(i+.5)*dx,y=top+ph-(v.v-low)/(high-low)*ph;run.push(`${x},${y}`);s+=`<circle cx="${x}" cy="${y}" r="4" fill="${se.color}"><title>${esc(`${se.name} · ${p}: ${fmt(v.v,2)} ${unit}\n${label(v.row)}`)}</title></circle>`});flush()}
let every=Math.max(1,Math.ceil(periods.length/12));periods.forEach((p,i)=>{if(i===periods.length-1||(i%every===0&&periods.length-1-i>=every*0.75))s+=`<text x="${left+(i+.5)*dx}" y="${h-31}" font-size="10" text-anchor="middle">${p}</text>`});return svg(s,w,h)+`<div class="legend">${series.map(q=>`<span><i class="sw" style="background:${q.color}"></i>${esc(q.name)}</span>`).join('')}</div>`}
function officeBarChart(geo,freq){const l=rows('Office',geo,freq,'Gross leasing'),c=rows('Office',geo,freq,'Completions'),v=rows('Office',geo,freq,'Vacancy');let per=timeline(freq,[...l,...c,...v].map(r=>r.E));if(!per.length)return msg('No office supply or leasing records at this frequency.');let max=Math.max(1,...[...l,...c].map(r=>r.L))*1.14,w=1050,h=370,left=62,right=65,top=30,bottom=58,ph=h-top-bottom,step=(w-left-right)/per.length,bw=Math.min(17,step*.29),s=plotAxes(w,h,left,top,right,bottom,0,max,0,100);let vals=[];for(let i=0;i<per.length;i++){let p=per[i],cx=left+(i+.5)*step;[['Completions','#bf90cf',-bw-1],['Gross leasing','#8148a0',1]].forEach(([m,color,offset])=>{let r=core('Office',geo,freq,m,p);if(!r)return;let bh=Math.max(0,r.L/max*ph);s+=`<rect x="${cx+offset}" y="${top+ph-bh}" width="${bw}" height="${bh}" fill="${color}"><title>${esc(`${p} · ${m}: ${fmt(r.L,2)} ${r.M}\n${label(r)}`)}</title></rect>`});let r=core('Office',geo,freq,'Vacancy',p);vals.push(r?{x:cx,y:top+ph-(r.L/100)*ph,r}:null)}let run=[];const flush=()=>{if(run.length>1)s+=`<polyline points="${run.join(' ')}" fill="none" stroke="#40465d" stroke-width="3"/>`;run=[]};vals.forEach((item,i)=>{if(!item){flush();return}run.push(`${item.x},${item.y}`);s+=`<circle cx="${item.x}" cy="${item.y}" r="4" fill="#40465d"><title>${esc(`${per[i]} · Vacancy: ${fmt(item.r.L,2)}%\n${label(item.r)}`)}</title></circle>`});flush();let every=Math.max(1,Math.ceil(per.length/12));per.forEach((p,i)=>{if(i===per.length-1||(i%every===0&&per.length-1-i>=every*0.75))s+=`<text x="${left+(i+.5)*step}" y="${h-32}" font-size="10" text-anchor="middle">${p}</text>`});return svg(s,w,h)+`<div class="legend"><span><i class="sw" style="background:#bf90cf"></i>New supply (mn sq ft)</span><span><i class="sw" style="background:#8148a0"></i>Gross leasing (mn sq ft)</span><span><i class="sw" style="background:#40465d"></i>Vacancy % (right axis)</span></div>`}
function officeKpi(metric,geo,freq,period){let r=core('Office',geo,freq,metric,period),previous=String(period).replace(/\d{4}/,x=>String(+x-1)),b=core('Office',geo,freq,metric,previous),y=r&&b&&b.L?100*(r.L/b.L-1):null;return `<article class="kpi"><div class="label">${esc(metric.toUpperCase())}</div><div class="num" title="${esc(label(r))}">${fmtN(r?.L,2)}</div><div class="unit">${esc(r?.M||'No observation for period')}</div><div class="change">YoY: ${y==null?'n/a':fmt(y,1)+'%'}</div><div class="source">${esc(r?.N||'Source missing')}</div></article>`}
office=function(){let geos=[CANON,TOP8,...[...new Set(DATA.filter(r=>r.sector==='Office'&&r.B&&!r.B.startsWith('India')).map(r=>r.B))].sort()];if(!geos.includes(state.geo))state.geo='Bengaluru';let obs=rows('Office',state.geo,state.freq).filter(r=>officeMetrics.includes(r.G)&&(!r.H||r.H==='All'));let pp=[...new Set(obs.map(r=>r.E))].filter(p=>periodParts(p).freq===state.freq).sort((a,b)=>periodKey(b)-periodKey(a));if(!pp.includes(state.period))state.period=pp[0]||'';let cov=officeMetrics.map(m=>({m,n:new Set(rows('Office',state.geo,state.freq,m).map(r=>r.E)).size}));let rent=rows('Office',state.geo,state.freq,'Average rent').filter(r=>!r.H||r.H==='All');let rentSeries=[{name:'Average rent',color:'#85418e',values:rent.map(r=>({period:r.E,v:r.L,row:r}))}];$('app').innerHTML=`<div class="filters"><div class="filter"><label>GEOGRAPHY</label>${sel('geo',geos,state.geo)}</div><div class="filter"><label>FREQUENCY</label>${toggle('freq',['Annual','Half-yearly','Quarterly'],state.freq)}</div><div class="filter"><label>PERIOD</label>${sel('period',pp,state.period)}</div></div><div class="eyebrow">${esc(state.geo)} · ${esc(state.freq)} · ${esc(state.period)}</div><h1>Office market</h1><p class="lead">Supply, leasing and vacancy are independently sourced. A quarter or half-year a publisher did not print is filled only by a labelled method of the research database (for example stock-flow or interpolation between the half-year ends, or the half-year less the other quarter); hover a figure for its method and source.</p><div class="kpis">${officeMetrics.map(m=>officeKpi(m,state.geo,state.freq,state.period)).join('')}</div><div class="panels"><section class="panel"><h3>Supply, leasing and vacancy</h3><div class="sub">Clustered completions and leasing · vacancy (%) on right axis</div>${officeBarChart(state.geo,state.freq)}</section><section class="panel"><h3>Average rent · ${esc(state.freq)}</h3><div class="sub">₹ per sq ft per month where published</div>${lineChart(rentSeries,state.freq,'₹/sq ft/month')}</section></div><div class="warning">Source coverage at ${esc(state.freq)}: ${cov.map(x=>`${x.m}: ${x.n} periods`).join(' · ')}. For quarterly views, vacancy and rents may genuinely have no published quarterly records. No interpolation is applied.</div>`;bindFilters()};
/* ------------------------------------------------------------------ Price Bands v4 (research database v2.6)
   One chart per price band, laid out like the Residential tab: launches and sales as grouped bars, and unsold stock,
   months to sell or the city's average price as a line on the right axis. Every value is a workbook row (DB_Bands ->
   Residential_DB); the workbook says whether a band figure is printed, derived from printed figures by an identity, or
   reconciled by its band model, and the chart shows which (solid / striped / hatched). Nothing is computed in the browser. */
const BAND_SCHEMES={
 'ANAROCK budget bands':{pub:'ANAROCK',short:'ANAROCK',freqs:['Annual','Half-yearly','Quarterly'],
  bands:[[0,40,'< ₹40 lakh'],[40,80,'₹40–80 lakh'],[80,150,'₹80 lakh–1.5 cr'],[150,250,'₹1.5–2.5 cr'],[250,null,'> ₹2.5 cr']]},
 'Knight Frank ticket sizes':{pub:'Knight Frank',short:'Knight Frank',freqs:['Annual','Half-yearly'],
  bands:[[0,50,'< ₹50 lakh (< INR 5 mn)'],[50,100,'₹50 lakh–1 cr (INR 5–10 mn)'],[100,null,'> ₹1 cr (> INR 10 mn)']]},
 'Knight Frank detailed ticket sizes':{pub:'Knight Frank',short:'Knight Frank (detailed)',freqs:['Annual','Half-yearly'],
  bands:[[0,50,'< ₹50 lakh'],[50,100,'₹50 lakh–1 cr'],[100,200,'₹1–2 cr'],[200,500,'₹2–5 cr'],[500,1000,'₹5–10 cr'],[1000,2000,'₹10–20 cr'],[2000,5000,'₹20–50 cr'],[5000,null,'> ₹50 cr']]}};
const BAND_METRIC={L:'Launches by budget band',X:'Sales by budget band',S:'Unsold inventory by budget band',MTS:'Months to sell by budget band',
 LS:'Launches budget share',XS:'Sales budget share',SS:'Unsold inventory budget share'};
const BAND_LINES=['Unsold inventory','Months to sell','Average price'];
const BAND_FREQS=['Annual','Half-yearly','Quarterly'];
const bandColors=['#0b7f8c','#5bb8c1','#b49bdb','#d89a64','#6371b3','#9a9d54','#ab6089','#6ca689'];
const edgeKey=(lo,hi)=>`${Number(lo)}|${hi==null||hi===''?'inf':Number(hi)}`;
function bandOrigin(r){
 const n=String(r?.N||'');
 if(n.startsWith('MODELLED'))return {name:'Modelled',rank:2};
 if(n.startsWith('DERIVED'))return {name:'Derived',rank:1};
 return {name:'Printed',rank:0};
}
let bandIdxCache=null;
function bandIndex(){
 if(bandIdxCache&&bandIdxCache.ref===DATA)return bandIdxCache;
 const map=new Map(),cover=new Map(),price=new Map();
 const pref=r=>r.N==='MODELLED CONSENSUS'?0:/REPORTED/.test(r.N||'')?1:2;
 for(const r of DATA){
  if(r.sector!=='Residential'||!Number.isFinite(r.L))continue;
  if(r.G==='Average price'&&(!r.H||r.H==='All')&&(!r.I||r.I==='All')){
   const k=[r.B,r.D,r.E].join('|'),p=price.get(k);if(!p||pref(r)<pref(p))price.set(k,r);continue;
  }
  if(r.H!=='Budget / ticket-size')continue;
  const e=edgeKey(r.J,r.K),k=[r.O,r.G,r.B,r.D,r.E,e].join('|'),prev=map.get(k);
  // one row per band and period; a printed figure would win over a derived or modelled one (the workbook has one row)
  if(!prev||bandOrigin(r).rank<bandOrigin(prev).rank)map.set(k,r);
  const ck=[r.O,r.G,r.B,r.D].join('|');if(!cover.has(ck))cover.set(ck,new Map());
  const pm=cover.get(ck);if(!pm.has(r.E))pm.set(r.E,new Set());pm.get(r.E).add(e);
 }
 bandIdxCache={ref:DATA,map,cover,price,memo:new Map()};return bandIdxCache;
}
function bandRow(scheme,metric,geo,freq,period,band){
 const sc=BAND_SCHEMES[scheme];
 return bandIndex().map.get([sc.pub,metric,geo,freq,period,edgeKey(band[0],band[1])].join('|'))||null;
}
/* periods where the scheme's whole band set is in the workbook for every measure in need (default: launches and sales,
   so that the main chart has both bars in every period), on a continuous calendar */
function schemePeriods(scheme,geo,freq,need=[BAND_METRIC.L,BAND_METRIC.X]){
 const ix=bandIndex(),mk=['P',scheme,geo,freq,...need].join('|');if(ix.memo.has(mk))return ix.memo.get(mk);
 const sc=BAND_SCHEMES[scheme],ek=sc.bands.map(b=>edgeKey(b[0],b[1]));let s=null;
 if(sc.freqs.includes(freq))for(const m of need){const pm=ix.cover.get([sc.pub,m,geo,freq].join('|')),got=new Set();
  if(pm)for(const [p,set] of pm)if(ek.every(e=>set.has(e)))got.add(p);s=s==null?got:new Set([...s].filter(p=>got.has(p)))}
 const out=timeline(freq,[...(s||[])]);ix.memo.set(mk,out);return out;
}
function schemeGeos(scheme){
 const ix=bandIndex(),mk='G|'+scheme;if(ix.memo.has(mk))return ix.memo.get(mk);
 const sc=BAND_SCHEMES[scheme],g=new Set();
 for(const k of ix.cover.keys()){const [o,m,b,d]=k.split('|');if(o===sc.pub&&m===BAND_METRIC.L&&sc.freqs.includes(d)&&schemePeriods(scheme,b,d).length)g.add(b)}
 ix.memo.set(mk,g);return g;
}
const schemeHas=(scheme,geo,freq)=>schemePeriods(scheme,geo,freq).length>0;
function cityPrice(geo,freq,period){return bandIndex().price.get([geo,freq,period].join('|'))||null}
function bandDefs(){return `<defs>${bandColors.concat(['#80bfc5','#008f99']).map((c,i)=>`<pattern id="bhatch${i}" patternUnits="userSpaceOnUse" width="6" height="6" patternTransform="rotate(45)"><rect width="6" height="6" fill="#ffffff"/><rect width="6" height="6" fill="${c}" opacity=".28"/><line x1="0" y1="0" x2="0" y2="6" stroke="${c}" stroke-width="2.6"/></pattern><pattern id="bstripe${i}" patternUnits="userSpaceOnUse" width="7" height="7" patternTransform="rotate(45)"><rect width="7" height="7" fill="${c}"/><line x1="0" y1="0" x2="0" y2="7" stroke="#ffffff" stroke-width="1.5" opacity=".6"/></pattern>`).join('')}</defs>`}
function bandFill(color,ci,origin){return origin==='Modelled'?`url(#bhatch${ci})`:origin==='Derived'?`url(#bstripe${ci})`:color}
function bandTip(lines,r){return esc([...lines,'',`Origin: ${bandOrigin(r).name} (${r?.N||'—'})`,`Method: ${r?.P||'—'}`,`Source: ${r?.S||'—'}`,r?.T?`Total from: ${r.T}`:'',`Note: ${r?.U||'—'}`].filter(x=>x!=='').join('\n'))}
const axisNum=v=>fmt(v,Math.abs(v)<20&&v!==0&&Math.abs(v-Math.round(v))>1e-9?1:0);
// a round axis maximum: 4 equal steps of 1, 2, 2.5 or 5 x 10^k
function niceMax(v){if(!(v>0))return 1;const raw=v/4,p=Math.pow(10,Math.floor(Math.log10(raw))),m=raw/p;return 4*p*(m<=1?1:m<=2?2:m<=2.5?2.5:m<=5?5:10)}
// period labels: about n evenly spaced, always the last one, never two on top of each other
function labelIdx(n,maxLabels){const every=Math.max(1,Math.ceil(n/maxLabels)),out=[];for(let i=0;i<n;i+=every)out.push(i);if(out.at(-1)!==n-1){if(out.length>1&&n-1-out.at(-1)<every*0.75)out.pop();out.push(n-1)}return out}
function bandAxes(w,h,left,top,right,bottom,max,rMin,rMax){let ph=h-top-bottom,s='';for(let j=0;j<=4;j++){let y=top+j*ph/4;s+=`<line x1="${left}" y1="${y}" x2="${w-right}" y2="${y}" stroke="#dadfe0"/><text x="${left-8}" y="${y+4}" font-size="12" fill="#777" text-anchor="end">${axisNum((1-j/4)*max)}</text>`;if(rMax!=null)s+=`<text x="${w-7}" y="${y+4}" text-anchor="end" font-size="11" fill="#555">${axisNum(rMax-(rMax-rMin)*j/4)}</text>`}return s}
function bandChart(scheme,geo,freq,bi,line,mode){
 const sc=BAND_SCHEMES[scheme],band=sc.bands[bi],share=mode==='Share %';
 const pp=schemePeriods(scheme,geo,freq);
 if(!pp.length)return msg(`No ${sc.short} band figures for ${geo} at ${freq.toLowerCase()} frequency.`);
 const mL=share?BAND_METRIC.LS:BAND_METRIC.L,mX=share?BAND_METRIC.XS:BAND_METRIC.X;
 const data=pp.map(p=>{
  const g=m=>bandRow(scheme,m,geo,freq,p,band);
  const d={p,l:g(mL),x:g(mX),lc:g(BAND_METRIC.L),xc:g(BAND_METRIC.X),stc:g(BAND_METRIC.S),sts:g(BAND_METRIC.SS),mts:g(BAND_METRIC.MTS),ls:g(BAND_METRIC.LS),xs:g(BAND_METRIC.XS),price:cityPrice(geo,freq,p)};
  d.y=line==='Unsold inventory'?(share?d.sts:d.stc):line==='Months to sell'?d.mts:d.price;return d;
 });
 const w=1080,h=360,left=62,right=62,top=22,bottom=56,ph=h-top-bottom,dx=(w-left-right)/data.length,bw=Math.max(2,Math.min(18,dx*.31));
 const bars=data.flatMap(d=>[d.l?.L,d.x?.L]).filter(Number.isFinite);
 const high=niceMax(Math.max(share?5:1,...bars)*1.04);
 const yv=data.map(d=>d.y?.L).filter(Number.isFinite);
 const y2max=niceMax(Math.max(1,...yv)*1.04),y2min=0;
 let s=bandDefs()+bandAxes(w,h,left,top,right,bottom,high,y2min,yv.length?y2max:null);
 s+=`<text x="${left}" y="12" font-size="12" fill="#666">${share?'% of all launches / sales in the period':'Units'}</text>`;
 s+=`<text x="${w-7}" y="12" font-size="12" fill="#666" text-anchor="end">${esc(line==='Average price'?'₹ per sq ft (city average)':line==='Months to sell'?'Months':share?'% of unsold stock':'Unsold units')}</text>`;
 const cnt=r=>r?`${fmt(r.L,0)} ${r.M||'units'}`:'not available';
 const pct=r=>r?` (${fmt(r.L,1)}% of the period's total)`:'';
 const detail=d=>[`${geo} · ${d.p} · ${band[2]} · ${sc.short}`,`Launches: ${cnt(d.lc)}${pct(d.ls)}`,`Sales: ${cnt(d.xc)}${pct(d.xs)}`,
   `Unsold stock at the period end: ${cnt(d.stc)}${d.sts?` (${fmt(d.sts.L,1)}% of all unsold stock)`:''}`,
   `Months to sell: ${d.mts?fmt(d.mts.L,1):'not shown (fewer than 30 units sold in 12 months, or over 20 years of stock)'}`,
   `City average price: ${d.price?`${fmt(d.price.L,0)} ${d.price.M||''} (not published by band)`:'not available'}`];
 const pts=[],dots=[];
 data.forEach((d,i)=>{const cx=left+(i+.5)*dx;
  [['l','#80bfc5',8,-bw-1],['x','#008f99',9,1]].forEach(([k,col,ci,off])=>{const r=d[k];if(!r)return;const o=bandOrigin(r).name,bh=Math.max(0,r.L/high*ph);
   s+=`<rect x="${cx+off}" y="${top+ph-bh}" width="${bw}" height="${bh}" fill="${bandFill(col,ci,o)}"${o==='Modelled'?` stroke="${col}" stroke-width="1"`:''}><title>${bandTip([`${k==='l'?'LAUNCHES':'SALES'} · ${o.toUpperCase()}`,...detail(d)],r)}</title></rect>`});
  const r=d.y;
  if(r&&yv.length){const yy=top+ph-(r.L-y2min)/(y2max-y2min)*ph,o=line==='Average price'?'Printed':bandOrigin(r).name;pts.push([cx,yy]);
   dots.push(`<circle cx="${cx}" cy="${yy}" r="${o==='Modelled'?3.6:4.2}" fill="${o==='Modelled'?'#fff':'#424554'}" stroke="#424554" stroke-width="2"><title>${bandTip([`${line.toUpperCase()}${line==='Average price'?' · CITY AVERAGE':' · '+o.toUpperCase()}`,...detail(d)],r)}</title></circle>`)}
  else pts.push(null)});
 let run=[];const flush=()=>{if(run.length>1)s+=`<polyline points="${run.map(q=>q.join(',')).join(' ')}" stroke="#424554" stroke-width="2.6" fill="none"/>`;run=[]};pts.forEach(q=>q?run.push(q):flush());flush();
 s+=dots.join('');
 labelIdx(data.length,12).forEach(i=>{s+=`<text x="${left+(i+.5)*dx}" y="${h-26}" font-size="11" text-anchor="middle" fill="#60676a">${esc(data[i].p)}</text>`});
 const n={Printed:0,Derived:0,Modelled:0};data.forEach(d=>[d.l,d.x].forEach(r=>{if(r)n[bandOrigin(r).name]++}));
 const nl={Printed:0,Derived:0,Modelled:0};if(line!=='Average price')data.forEach(d=>{if(d.y)nl[bandOrigin(d.y).name]++});
 const none=(r,c)=>!r&&c&&c.L===0; // nothing launched / sold in the period: no share to show
 const zeros=data.reduce((t,d)=>t+(none(d.l,d.lc)?1:0)+(none(d.x,d.xc)?1:0),0);
 const gaps=data.filter(d=>(!d.l&&!none(d.l,d.lc))||(!d.x&&!none(d.x,d.xc))).length,lgaps=data.filter(d=>!d.y).length;
 const lp=schemePeriods(scheme,geo,freq,[BAND_METRIC.L]),early=lp.length&&lp[0]!==pp[0]&&lp.indexOf(pp[0])>0?lp.slice(0,lp.indexOf(pp[0])):[];
 const earlyTxt=early.length?` The printed launch mix also covers ${early[0]}${early.length>1?` to ${early.at(-1)}`:''} (Band mix below); sales and unsold stock by band start in ${pp[0]}, so the bars start there.`:'';
 const lineLabel=line==='Average price'?'City average price (right axis); no publisher prints price by band':line==='Months to sell'?'Months to sell in this band (right axis)':`Unsold stock in this band at the period end (right axis${share?', % of all unsold stock':''})`;
 return svg(s,w,h)+`<div class="legend"><span><i class="sw" style="background:#80bfc5"></i>Launches</span><span><i class="sw" style="background:#008f99"></i>Sales</span><span><i class="sw" style="background:#424554"></i>${esc(lineLabel)}</span><span><i class="sw" style="background:#5f6670"></i>Printed (solid; also printed periods or cities added up)</span><span><i class="sw" style="background:repeating-linear-gradient(45deg,#5f6670 0 3px,#c9cdd2 3px 4.5px)"></i>Derived by an identity (striped)</span><span><i class="sw" style="background:repeating-linear-gradient(45deg,#5f6670 0 2px,#ffffff 2px 5px);outline:1px solid #5f6670"></i>Modelled (hatched bars, hollow points)</span></div><p class="muted">${data.length} periods · launch and sales bars: ${n.Printed} printed, ${n.Derived} derived, ${n.Modelled} modelled${line!=='Average price'?` · line: ${nl.Printed} printed, ${nl.Derived} derived, ${nl.Modelled} modelled`:''}${zeros?` · ${zeros} bar(s) where nothing was launched or sold in the period`:''}${gaps?` · ${gaps} period(s) without a bar`:''}${lgaps?` · ${lgaps} period(s) without a line point${line==='Months to sell'?' (months to sell is left out where a band sold fewer than 30 units in 12 months or would take over 20 years)':''}`:''}. Hover a bar or point for the figure, how it was obtained and its source.${esc(earlyTxt)}</p>`;
}
function bandMix(scheme,geo,freq,metric,title){
 const sc=BAND_SCHEMES[scheme],pp=schemePeriods(scheme,geo,freq,[metric]);
 if(!pp.length)return msg('No band figures.');
 const w=520,h=300,left=44,right=8,top=12,bottom=40,ph=h-top-bottom,dx=(w-left-right)/pp.length,bw=Math.max(2,Math.min(26,dx*.74));
 let s=bandDefs();for(let j=0;j<=4;j++){let y=top+j*ph/4;s+=`<line x1="${left}" y1="${y}" x2="${w-right}" y2="${y}" stroke="#dadfe0"/><text x="${left-6}" y="${y+4}" font-size="12" fill="#777" text-anchor="end">${100-25*j}%</text>`}
 pp.forEach((p,i)=>{const cx=left+(i+.5)*dx;let base=top+ph;
  sc.bands.forEach((b,bi)=>{const r=bandRow(scheme,metric,geo,freq,p,b);if(!r)return;const bh=Math.max(0,Math.min(100,r.L))/100*ph,o=bandOrigin(r).name,ci=bi%bandColors.length;
   s+=`<rect x="${cx-bw/2}" y="${base-bh}" width="${bw}" height="${bh}" fill="${bandFill(bandColors[ci],ci,o)}"><title>${bandTip([`${geo} · ${p} · ${sc.short}`,`${title} · ${b[2]}: ${fmt(r.L,1)}% (${o.toLowerCase()})`],r)}</title></rect>`;base-=bh})});
 const li=labelIdx(pp.length,5);li.forEach((i,k)=>{const cx=left+(i+.5)*dx,end=k===li.length-1&&li.length>1;s+=`<text x="${end?Math.min(w-2,cx+bw/2):Math.max(2,cx-(k===0?bw/2:0))}" y="${h-18}" font-size="12" text-anchor="${end?'end':k===0?'start':'middle'}" fill="#60676a">${esc(pp[i])}</text>`});
 return `<svg class="mixchart" viewBox="0 0 ${w} ${h}" preserveAspectRatio="xMidYMid meet">${s}</svg>`;
}
bands=function(){
 const schemes=Object.keys(BAND_SCHEMES);
 if(!schemes.includes(state.bandScheme))state.bandScheme=schemes[0];
 if(!BAND_FREQS.includes(state.freq))state.freq='Annual';
 const known=new Set(schemes.flatMap(s=>[...schemeGeos(s)]));
 const geos=[CANON,TOP8,...[...known].filter(g=>!g.startsWith('India')).sort()].filter(g=>known.has(g));
 if(!geos.includes(state.geo))state.geo=geos.includes(CANON)?CANON:geos[0];
 // a scheme without figures for this geography and frequency falls back to one that has them
 // the frequency shown on this page (state.freq is shared with the other tabs and is left as chosen)
 let freq=state.freq,note='';
 if(!schemes.some(s=>schemeHas(s,state.geo,freq))){
  const f2=['Half-yearly','Annual'].find(f=>schemes.some(s=>schemeHas(s,state.geo,f)));
  if(f2){note=`No publisher prints ${freq.toLowerCase()} band figures for ${state.geo} (ANAROCK's bands cover its seven cities and India (Top 7); Knight Frank's ticket sizes are half-yearly and annual): showing ${f2.toLowerCase()} figures.`;freq=f2}
 }
 if(!schemeHas(state.bandScheme,state.geo,freq)){
  const alt=schemes.find(s=>schemeHas(s,state.geo,freq));
  if(alt){note+=(note?' ':'')+`${state.bandScheme} has no ${freq.toLowerCase()} figures for ${state.geo}; showing ${alt}.`;state.bandScheme=alt;state.bandIdx=0}
 }
 const sc=BAND_SCHEMES[state.bandScheme];
 const bi=Math.max(0,Math.min(sc.bands.length-1,Number(state.bandIdx)||0));state.bandIdx=bi;
 if(!BAND_LINES.includes(state.bandLine))state.bandLine='Unsold inventory';
 const view=state.bandMode==='Share %'?'Share %':'Units';state.bandMode=view;
 const schemeOpts=schemes.map(s=>`<option value="${esc(s)}" ${s===state.bandScheme?'selected':''}${schemeHas(s,state.geo,freq)?'':' disabled'}>${esc(s)}</option>`).join('');
 const bandOpts=sc.bands.map((b,i)=>`<option value="${i}" ${i===bi?'selected':''}>${esc(b[2])}</option>`).join('');
 const pp=schemePeriods(state.bandScheme,state.geo,freq);
 $('app').innerHTML=`<div class="filters"><div class="filter"><label>GEOGRAPHY</label>${sel('geo',geos,state.geo)}</div><div class="filter"><label>FREQUENCY</label>${toggle('freq',BAND_FREQS,freq)}</div><div class="filter"><label>BAND SCHEME</label><select id="bandScheme">${schemeOpts}</select></div><div class="filter"><label>PRICE BAND</label><select id="bandIdx">${bandOpts}</select></div><div class="filter"><label>SHOW AS</label>${toggle('bandMode',['Units','Share %'],view)}</div></div>
<div class="eyebrow">${esc(state.geo)} · ${esc(freq)} · ${esc(sc.short)}${pp.length?` · ${esc(pp[0])} to ${esc(pp.at(-1))}`:''}</div><h1>Residential price bands</h1><p class="lead">Launches and sales in one price band, with the band's unsold stock, its months to sell or the city's average price as a line. Each publisher's bands are kept as it defines them. Every figure is printed by the publisher, derived from printed figures, or reconciled by the database's band model, and the chart shows which.</p>${note?`<div class="warning">${esc(note)}</div>`:''}
<div class="panels"><section class="panel full"><div class="panelhead"><h3>Launches and sales · ${esc(sc.bands[bi][2])}</h3>${toggle('bandLine',BAND_LINES,state.bandLine)}</div><div class="sub">Grouped bars · ${view==='Share %'?'the band\'s share of all launches and sales in the period (%)':'units'} · line on the right axis · hover for the figure, its origin and source</div>${bandChart(state.bandScheme,state.geo,freq,bi,state.bandLine,view)}</section>
<section class="panel full"><h3>Band mix · ${esc(sc.short)} · ${esc(state.geo)}</h3><div class="sub">Each band's share of launches, sales and unsold stock (100% stacked) · solid = printed, striped = derived, hatched = modelled · hover for the figure</div><div class="mixgrid"><div><b>Launches</b>${bandMix(state.bandScheme,state.geo,freq,BAND_METRIC.LS,'Launch share')}</div><div><b>Sales</b>${bandMix(state.bandScheme,state.geo,freq,BAND_METRIC.XS,'Sales share')}</div><div><b>Unsold stock</b>${bandMix(state.bandScheme,state.geo,freq,BAND_METRIC.SS,'Share of unsold stock')}</div></div><div class="legend">${sc.bands.map((b,i)=>`<span><i class="sw" style="background:${bandColors[i%bandColors.length]}"></i>${esc(b[2])}</span>`).join('')}</div></section></div>
<div class="warning"><strong>How the band figures are obtained (research database v2.6, Method_Notes 27-33).</strong> <b>Printed</b>: the publisher's own band figure (its printed share x its printed total), or printed figures added up (two printed quarters, two printed half-years, the printed cities). <b>Derived</b>: fixed by printed figures through an identity - a Q4 launch mix is ANAROCK's calendar-year mix less its printed Q1-Q3; a city is ANAROCK's printed India figure less the six other printed cities; Knight Frank launches by ticket size are closing stock - opening stock + sales; a year-ago stock is implied by the year-on-year change Knight Frank prints; a half-year, year or India figure that adds up derived figures is derived, and one that adds up any modelled figure is modelled. <b>Modelled</b>: reconciled by the band model, which keeps every printed band figure and every printed total exactly and closes each band's stock-flow. ANAROCK prints no sales by band, so its sales by band are always modelled; so is the division of a printed aggregate band (for example Knight Frank's > INR 5 mn) between the finer bands; so are the stock mixes it did not print (2018, Q2 2019, Q1-Q3 2020, December 2023, June 2024 in part, December 2025 and 2026) and Knight Frank's launches and stock before it printed them (before 2023 and before H2 2022). Months to sell = unsold stock / sales of the 12 months to that date x 12. No publisher prints prices by band, so the price line is the city's average price. ANAROCK and Knight Frank bands are not comparable with each other (different edges, coverage and price bases): compare within a scheme.</div>`;
 $('geo').onchange=e=>{state.geo=e.target.value;render()};
 document.querySelectorAll('#freq button').forEach(b=>b.onclick=()=>{state.freq=b.dataset.value;render()});
 $('bandScheme').onchange=e=>{state.bandScheme=e.target.value;state.bandIdx=0;render()};
 $('bandIdx').onchange=e=>{state.bandIdx=Number(e.target.value);render()};
 document.querySelectorAll('#bandMode button').forEach(b=>b.onclick=()=>{state.bandMode=b.dataset.value;render()});
 document.querySelectorAll('#bandLine button').forEach(b=>b.onclick=()=>{state.bandLine=b.dataset.value;render()});
};
const st=document.createElement('style');st.textContent='.panel.full{grid-column:1/-1}.panel.full .chart{height:360px}.panel .filters{gap:9px}.panel select{max-width:250px}.warning{line-height:1.6}.mixgrid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}.mixgrid b{font-size:12px;color:#444}.mixchart{width:100%;height:auto;display:block}@media(max-width:820px){.mixgrid{grid-template-columns:1fr}}';document.head.appendChild(st);
})();
