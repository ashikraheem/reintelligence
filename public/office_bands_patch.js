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
// For measures with legitimate omissions (especially months to sell), retain periods where any band is observed.
function schemeObservedPeriods(scheme,geo,freq,metric){
 const sc=BAND_SCHEMES[scheme],pm=bandIndex().cover.get([sc.pub,metric,geo,freq].join('|'));
 if(!pm)return [];
 const edges=sc.bands.map(b=>edgeKey(b[0],b[1]));
 return timeline(freq,[...pm].filter(([,set])=>edges.some(e=>set.has(e))).map(([p])=>p));
}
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
function bandMetricChart(scheme,geo,freq,metric,title,unit){
 const sc=BAND_SCHEMES[scheme],pp=schemeObservedPeriods(scheme,geo,freq,metric);
 if(!pp.length)return msg(`No ${title.toLowerCase()} by band for ${geo} at ${freq.toLowerCase()} frequency.`);
 const data=pp.map(p=>({p,values:sc.bands.map(b=>bandRow(scheme,metric,geo,freq,p,b))}));
 const values=data.flatMap(d=>d.values.map(r=>r?.L)).filter(Number.isFinite);
 const high=niceMax(Math.max(1,...values)*1.04);
 const w=1080,h=360,left=62,right=20,top=24,bottom=56,ph=h-top-bottom,dx=(w-left-right)/data.length;
 const clusterW=Math.min(dx*.86,96),slot=clusterW/sc.bands.length,bw=Math.max(1.5,slot*.78);
 let s=bandDefs()+bandAxes(w,h,left,top,right,bottom,high,0,null);
 s+=`<text x="${left}" y="13" font-size="12" fill="#666">${esc(unit==='homes'?'Homes (absolute counts)':'Months')}</text>`;
 const n={Printed:0,Derived:0,Modelled:0};
 data.forEach((d,i)=>{
  const cx=left+(i+.5)*dx;
  d.values.forEach((r,j)=>{
   if(!r)return;
   const origin=bandOrigin(r).name;n[origin]++;
   const bh=Math.max(0,r.L/high*ph),x=cx-clusterW/2+j*slot+(slot-bw)/2,ci=j%bandColors.length;
   const value=fmt(r.L,unit==='months'?1:0);
   s+=`<rect x="${x}" y="${top+ph-bh}" width="${bw}" height="${bh}" fill="${bandFill(bandColors[ci],ci,origin)}"${origin==='Modelled'?` stroke="${bandColors[ci]}" stroke-width=".8"`:''}><title>${bandTip([`${title.toUpperCase()} · ${sc.bands[j][2]} · ${origin.toUpperCase()}`,`${geo} · ${d.p} · ${sc.short}`,`Value: ${value} ${r.M||unit}`],r)}</title></rect>`;
  });
 });
 labelIdx(data.length,12).forEach(i=>{s+=`<text x="${left+(i+.5)*dx}" y="${h-26}" font-size="11" text-anchor="middle" fill="#60676a">${esc(data[i].p)}</text>`});
 const bandLegend=sc.bands.map((b,i)=>`<span><i class="sw" style="background:${bandColors[i%bandColors.length]}"></i>${esc(b[2])}</span>`).join('');
 const slots=data.length*sc.bands.length,missing=slots-values.length;
 return svg(s,w,h)+`<div class="legend">${bandLegend}</div><div class="legend"><span><i class="sw" style="background:#5f6670"></i>Printed (solid; includes printed figures added up)</span><span><i class="sw" style="background:repeating-linear-gradient(45deg,#5f6670 0 3px,#c9cdd2 3px 4.5px)"></i>Derived by an identity (striped)</span><span><i class="sw" style="background:repeating-linear-gradient(45deg,#5f6670 0 2px,#fff 2px 5px);outline:1px solid #5f6670"></i>Modelled (hatched)</span></div><p class="muted">${data.length} reporting periods · ${values.length} observed band-period values${missing?` · ${missing} band-period value(s) not reported or not meaningful`:''} · ${n.Printed} printed, ${n.Derived} derived, ${n.Modelled} modelled. All bars use absolute ${unit==='homes'?'home counts':'months-to-sell values'}; no percentage shares are plotted. Hover a bar for its value, classification, method and source.</p>`;
}
function bandAveragePriceChart(geo,freq){
 const values=[...bandIndex().price.values()].filter(r=>r.B===geo&&r.D===freq).sort((a,b)=>periodKey(a.E)-periodKey(b.E));
 if(!values.length)return msg(`No city average-price observations for ${geo} at ${freq.toLowerCase()} frequency.`);
 return lineChart([{name:'City average price',color:'#85418e',values:values.map(r=>({period:r.E,v:r.L,row:r}))}],freq,'₹/sq ft');
}
bands=function(){
 const schemes=Object.keys(BAND_SCHEMES);
 if(!schemes.includes(state.bandScheme))state.bandScheme=schemes[0];
 if(!BAND_FREQS.includes(state.freq))state.freq='Annual';
 const known=new Set(schemes.flatMap(s=>[...schemeGeos(s)]));
 const geos=[CANON,TOP8,...[...known].filter(g=>!g.startsWith('India')).sort()].filter(g=>known.has(g));
 if(!geos.includes(state.geo))state.geo=geos.includes(CANON)?CANON:geos[0];
 // A scheme without figures for this geography and frequency falls back to one that has them.
 // The frequency shown on this page (state.freq is shared with the other tabs) is left as chosen.
 let freq=state.freq,note='';
 if(!schemes.some(s=>schemeHas(s,state.geo,freq))){
  const f2=['Half-yearly','Annual'].find(f=>schemes.some(s=>schemeHas(s,state.geo,f)));
  if(f2){note=`No publisher prints ${freq.toLowerCase()} band figures for ${state.geo} (ANAROCK's bands cover its seven cities and India (Top 7); Knight Frank's ticket sizes are half-yearly and annual): showing ${f2.toLowerCase()} figures.`;freq=f2}
 }
 if(!schemeHas(state.bandScheme,state.geo,freq)){
  const alt=schemes.find(s=>schemeHas(s,state.geo,freq));
  if(alt){note+=(note?' ':'')+`${state.bandScheme} has no ${freq.toLowerCase()} figures for ${state.geo}; showing ${alt}.`;state.bandScheme=alt}
 }
 const sc=BAND_SCHEMES[state.bandScheme];
 const allPeriods=timeline(freq,[
  ...schemePeriods(state.bandScheme,state.geo,freq,[BAND_METRIC.L]),
  ...schemePeriods(state.bandScheme,state.geo,freq,[BAND_METRIC.X]),
  ...schemePeriods(state.bandScheme,state.geo,freq,[BAND_METRIC.S]),
  ...schemePeriods(state.bandScheme,state.geo,freq,[BAND_METRIC.MTS])
 ]);
 const schemeOpts=schemes.map(s=>`<option value="${esc(s)}" ${s===state.bandScheme?'selected':''}${schemeHas(s,state.geo,freq)?'':' disabled'}>${esc(s)}</option>`).join('');
 $('app').innerHTML=`<div class="filters"><div class="filter"><label>GEOGRAPHY</label>${sel('geo',geos,state.geo)}</div><div class="filter"><label>FREQUENCY</label>${toggle('freq',BAND_FREQS,freq)}</div><div class="filter"><label>BAND SCHEME</label><select id="bandScheme">${schemeOpts}</select></div></div>
<div class="eyebrow">${esc(state.geo)} · ${esc(freq)} · ${esc(sc.short)}${allPeriods.length?` · ${esc(allPeriods[0])} to ${esc(allPeriods.at(-1))}`:''}</div><h1>Residential price bands</h1><p class="lead">Every publisher-defined price band is included in the clustered charts; there is no price-band filter. Each reporting period groups the bands side by side, using absolute home counts for launches, sales and unsold stock (and months for the months-to-sell chart). The city's average price is shown separately because no publisher reports prices by individual band. Publisher schemes remain separate, and every bar retains its printed, derived or modelled classification and source.</p>${note?`<div class="warning">${esc(note)}</div>`:''}
<div class="band-chart-grid">
<section class="panel band-metric-card"><h3>Launches by price band</h3><div class="sub">Clustered bars · absolute number of homes launched</div>${bandMetricChart(state.bandScheme,state.geo,freq,BAND_METRIC.L,'Launches by budget band','homes')}</section>
<section class="panel band-metric-card"><h3>Sales by price band</h3><div class="sub">Clustered bars · absolute number of homes sold</div>${bandMetricChart(state.bandScheme,state.geo,freq,BAND_METRIC.X,'Sales by budget band','homes')}</section>
<section class="panel band-metric-card"><h3>Unsold inventory by price band</h3><div class="sub">Clustered bars · absolute number of unsold homes at period end</div>${bandMetricChart(state.bandScheme,state.geo,freq,BAND_METRIC.S,'Unsold inventory by budget band','homes')}</section>
<section class="panel band-metric-card"><h3>Months to sell by price band</h3><div class="sub">Clustered bars · months of inventory at the observed sales run rate; low-volume and extreme cases are omitted in the source dataset</div>${bandMetricChart(state.bandScheme,state.geo,freq,BAND_METRIC.MTS,'Months to sell by budget band','months')}</section>
<section class="panel band-metric-card"><h3>City average residential price</h3><div class="sub">₹ per sq ft · city-level context only, not a price for an individual band</div>${bandAveragePriceChart(state.geo,freq)}</section>
</div>
<div class="warning"><strong>How the band figures are obtained (research database v2.6, Method_Notes 27-33).</strong> <b>Printed</b>: the publisher's own band figure (its printed share x its printed total), or printed figures added up (two printed quarters, two printed half-years, the printed cities). <b>Derived</b>: fixed by printed figures through an identity - a Q4 launch mix is ANAROCK's calendar-year mix less its printed Q1-Q3; a city is ANAROCK's printed India figure less the six other printed cities; Knight Frank launches by ticket size are closing stock - opening stock + sales; a year-ago stock is implied by the year-on-year change Knight Frank prints; a half-year, year or India figure that adds up derived figures is derived, and one that adds up any modelled figure is modelled. <b>Modelled</b>: reconciled by the band model, which keeps every printed band figure and every printed total exactly and closes each band's stock-flow. ANAROCK prints no sales by band, so its sales by band are always modelled; so is the division of a printed aggregate band (for example Knight Frank's &gt; INR 5 mn) between the finer bands; so are the stock mixes it did not print (2018, Q2 2019, Q1-Q3 2020, December 2023, June 2024 in part, December 2025 and 2026) and Knight Frank's launches and stock before it printed them (before 2023 and before H2 2022). Months to sell = unsold stock / sales of the 12 months to that date x 12. No publisher prints prices by band, so the price line is the city's average price. ANAROCK and Knight Frank bands are not comparable with each other (different edges, coverage and price bases): compare within a scheme.</div>`;
 $('geo').onchange=e=>{state.geo=e.target.value;render()};
 document.querySelectorAll('#freq button').forEach(b=>b.onclick=()=>{state.freq=b.dataset.value;render()});
 $('bandScheme').onchange=e=>{state.bandScheme=e.target.value;render()};
};
const st=document.createElement('style');st.textContent='.panel.full{grid-column:1/-1}.panel.full .chart{height:360px}.panel .filters{gap:9px}.panel select{max-width:250px}.warning{line-height:1.6}.band-chart-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.band-metric-card{min-width:0;padding:12px}.band-metric-card h3{margin:0 0 4px}.band-metric-card .chart{height:320px}.band-metric-card .legend{gap:8px 12px}@media(max-width:980px){.band-chart-grid{grid-template-columns:1fr}}';document.head.appendChild(st);
})();
