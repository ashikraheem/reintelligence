/* Price-band data suite (research database v2.6, Method_Notes 27-33).
   The band layer is complete in the workbook: every band, period and geography of each publisher's band scheme has launches,
   sales, unsold stock and (where meaningful) months to sell, each labelled printed / derived / modelled. The dashboard draws
   these rows and computes nothing; this suite checks the rows and their identities. */
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const root=process.argv[2]||'.',rows=JSON.parse(fs.readFileSync(process.argv[3]));
const html=fs.readFileSync(root+'/public/index.html','utf8');
const patch=fs.readFileSync(root+'/public/office_bands_patch.js','utf8');
// 1. nothing is derived in the browser any more
assert(!/derivedAnnualSales|derivedAnnualShares|EXACT PERIOD AGGREGATION/.test(patch),'the page must not derive band figures itself');
const nodes={};const doc={head:{appendChild(){}},querySelector(){return {insertAdjacentHTML(){}}},body:{insertAdjacentHTML(){}},createElement(){return {style:{}}},querySelectorAll(){return []},getElementById(id){return nodes[id]||(nodes[id]={innerHTML:''})}};
const ctx={document:doc,console,setInterval(){},setTimeout(){},fetch(){},alert(){},prompt(){},Intl};vm.createContext(ctx);
vm.runInContext([...html.matchAll(/<script>([\s\S]*?)<\/script>/g)][0][1],ctx);
for(const f of ['dashboard_patch.js','office_bands_patch.js']){let code=fs.readFileSync(root+'/public/'+f,'utf8');if(f==='office_bands_patch.js')code=code.replace(/\}\)\(\);\s*$/,'globalThis.__bandTest={rows,bandRow,schemePeriods,BAND_SCHEMES,BAND_METRIC,bandOrigin};})();');vm.runInContext(code,ctx);}
ctx.sourceRows=rows;vm.runInContext('DATA=sourceRows',ctx);
const T=vm.runInContext('__bandTest',ctx);
// the page's rows() is a plain filter of the workbook rows
const r1=T.rows('Residential','Bengaluru','Annual','Sales by budget band','2024');
assert.strictEqual(JSON.stringify(r1.map(r=>r.A).sort()),JSON.stringify(rows.filter(r=>r.sector==='Residential'&&r.B==='Bengaluru'&&r.D==='Annual'&&r.G==='Sales by budget band'&&r.E==='2024').map(r=>r.A).sort()),'rows() is a plain filter');

const band=rows.filter(r=>r.sector==='Residential'&&r.H==='Budget / ticket-size'&&r.D!=='Release period');
const ek=(lo,hi)=>`${Number(lo)}|${hi==null||hi===''?'inf':Number(hi)}`;
const idx=new Map();let dup=[];
for(const r of band){const k=[r.O,r.G,r.B,r.D,r.E,ek(r.J,r.K)].join('|');if(idx.has(k))dup.push(k);idx.set(k,r)}
assert.strictEqual(dup.length,0,`one row per publisher, measure, geography, period and band: duplicates ${dup.slice(0,3)}`);
const get=(o,g,b,d,e,lo,hi)=>idx.get([o,g,b,d,e,ek(lo,hi)].join('|'));
// 2. labels: every band row says how it was obtained
const N_OK=new Set(['PUBLISHER BAND','PUBLISHER BAND / DERIVED','DERIVED BAND (IDENTITY)','MODELLED BAND ESTIMATE']);
for(const r of band){assert(N_OK.has(r.N),`${r.A}: classification ${r.N}`);
 if(r.N==='MODELLED BAND ESTIMATE')assert(/^Band model reconciled with every published band figure/.test(r.P||''),`${r.A}: modelled method text`);
 if(r.N==='DERIVED BAND (IDENTITY)')assert(/^Identity of published figures/.test(r.P||''),`${r.A}: derived method text`);
 assert(r.S&&String(r.S).length>3,`${r.A}: source / derivation text`);
 assert(Number.isFinite(r.L)&&r.L>=0,`${r.A}: value ${r.L}`);}
// 3. completeness
const Q=(a,b)=>{let o=[],[q,y]=a;while(y<b[1]||(y===b[1]&&q<=b[0])){o.push(`Q${q} ${y}`);q===4?(q=1,y++):q++}return o};
const H=(a,b)=>{let o=[],[h,y]=a;while(y<b[1]||(y===b[1]&&h<=b[0])){o.push(`H${h} ${y}`);h===2?(h=1,y++):h++}return o};
const Y=(a,b)=>Array.from({length:b-a+1},(_,i)=>String(a+i));
const C7=['NCR','Mumbai/MMR','Bengaluru','Pune','Hyderabad','Chennai','Kolkata'],C8=C7.concat(['Ahmedabad']);
const SPEC={
 'ANAROCK budget bands':{geos:C7.concat(['India (Top 7)']),per:{Quarterly:Q([1,2018],[3,2026]),'Half-yearly':H([1,2018],[1,2026]),Annual:Y(2018,2025)},stock0:{Quarterly:'Q4 2017','Half-yearly':'H2 2017',Annual:'2017'}},
 'Knight Frank ticket sizes':{geos:C8.concat(['India (Top 8)','India (Top 7)']),per:{'Half-yearly':H([1,2018],[1,2026]),Annual:Y(2018,2025)},stock0:{'Half-yearly':'H2 2017',Annual:'2017'}},
 'Knight Frank detailed ticket sizes':{geos:C8.concat(['India (Top 8)','India (Top 7)']),per:{'Half-yearly':H([1,2024],[1,2026]),Annual:Y(2024,2025)},stock0:{'Half-yearly':'H2 2023',Annual:'2023'}}};
const M=T.BAND_METRIC;let sets=0,shareSets=0;const zeroTotal=[];
for(const [name,sp] of Object.entries(SPEC)){const sc=T.BAND_SCHEMES[name];
 for(const geo of sp.geos)for(const [freq,pp] of Object.entries(sp.per)){
  for(const [mc,ms] of [[M.L,M.LS],[M.X,M.XS],[M.S,M.SS]])for(const p of (mc===M.S?[sp.stock0[freq],...pp]:pp)){
   const rs=sc.bands.map(b=>get(sc.pub,mc,geo,freq,p,b[0],b[1]));
   assert(rs.every(Boolean),`${name}: ${mc} ${geo} ${freq} ${p}: ${rs.filter(Boolean).length}/${sc.bands.length} bands`);sets++;
   const tot=rs.reduce((t,r)=>t+r.L,0),ss=sc.bands.map(b=>get(sc.pub,ms,geo,freq,p,b[0],b[1]));
   if(tot===0){zeroTotal.push(`${mc} ${geo} ${p}`);continue}
   assert(ss.every(Boolean),`${name}: ${ms} ${geo} ${freq} ${p}: shares missing`);shareSets++;
   const s=ss.reduce((t,r)=>t+r.L,0);assert(Math.abs(s-100)<=2.5,`${name}: ${ms} ${geo} ${freq} ${p}: shares add to ${s}`);
  }
  // the page shows every period of the span with both bars
  assert.strictEqual(JSON.stringify(T.schemePeriods(name,geo,freq)),JSON.stringify(pp),`${name} ${geo} ${freq}: chart periods`);
 }}
assert(zeroTotal.length<=4,`periods with nothing launched / sold: ${zeroTotal}`);
// 4. identities between frequencies and geographies (band units; each figure is rounded to whole units)
const sc5=T.BAND_SCHEMES['ANAROCK budget bands'],kf3=T.BAND_SCHEMES['Knight Frank ticket sizes'];let ids=0;
for(const geo of SPEC['ANAROCK budget bands'].geos)for(const b of sc5.bands){
 for(const y of Y(2018,2025)){
  for(const m of [M.L,M.X]){
   const q=[1,2,3,4].map(i=>get('ANAROCK',m,geo,'Quarterly',`Q${i} ${y}`,b[0],b[1]).L);
   const h=[1,2].map(i=>get('ANAROCK',m,geo,'Half-yearly',`H${i} ${y}`,b[0],b[1]).L),ar=get('ANAROCK',m,geo,'Annual',y,b[0],b[1]),a=ar.L;
   assert(Math.abs(h[0]-q[0]-q[1])<=1.5&&Math.abs(h[1]-q[2]-q[3])<=1.5,`${m} ${geo} ${y} ${b[2]}: half-years = quarters added (${h} vs ${q})`);
   // a printed calendar-year band (printed share x printed total) is kept as printed: it and its quarters (printed, or Q4 =
   // the year less Q1-Q3) agree within the rounding of the printed shares and ANAROCK's own year-vs-quarter totals (1.25% of
   // the year's launches / sales; the largest gap is 1.0%, Bengaluru 2024 80L-1.5Cr launches)
   const yearTot=sc5.bands.reduce((s,bb)=>s+get('ANAROCK',m,geo,'Annual',y,bb[0],bb[1]).L,0);
   const tol=/sum of/i.test(ar.P||'')?2.5:2.5+0.0125*yearTot;
   assert(Math.abs(a-q.reduce((s,v)=>s+v,0))<=tol,`${m} ${geo} ${y} ${b[2]}: year = quarters added (${a} vs ${q})`);ids+=3;
  }
  const s4=get('ANAROCK',M.S,geo,'Quarterly',`Q4 ${y}`,b[0],b[1]).L,sh=get('ANAROCK',M.S,geo,'Half-yearly',`H2 ${y}`,b[0],b[1]).L,sa=get('ANAROCK',M.S,geo,'Annual',y,b[0],b[1]).L;
  assert(Math.abs(s4-sh)<=0.5&&Math.abs(s4-sa)<=0.5,`unsold ${geo} ${y} ${b[2]}: December stock is one figure (${s4}, ${sh}, ${sa})`);ids++;
 }}
for(const geo of SPEC['Knight Frank ticket sizes'].geos)for(const b of kf3.bands)for(const y of Y(2018,2025)){
 for(const m of [M.L,M.X]){const h=[1,2].map(i=>get('Knight Frank',m,geo,'Half-yearly',`H${i} ${y}`,b[0],b[1]).L),a=get('Knight Frank',m,geo,'Annual',y,b[0],b[1]).L;
  assert(Math.abs(a-h[0]-h[1])<=1.5,`KF ${m} ${geo} ${y} ${b[2]}: year = H1 + H2 (${a} vs ${h})`);ids++}
 const s2=get('Knight Frank',M.S,geo,'Half-yearly',`H2 ${y}`,b[0],b[1]).L,sa=get('Knight Frank',M.S,geo,'Annual',y,b[0],b[1]).L;assert(Math.abs(s2-sa)<=0.5,`KF unsold ${geo} ${y}`);ids++;
}
// India = the cities added, where the row says so
for(const r of band.filter(r=>/sum of the (published )?cit/i.test(r.P||'')&&/by budget band$/.test(r.G)&&!/^Months/.test(r.G))){
 const members=r.B==='India (Top 8)'?C8:C7;const parts=members.map(c=>idx.get([r.O,r.G,c,r.D,r.E,ek(r.J,r.K)].join('|')));
 if(parts.some(x=>!x))continue;assert(Math.abs(parts.reduce((s,x)=>s+x.L,0)-r.L)<=members.length,`${r.A}: India = cities (${r.L})`);ids++;}
// 5. stock-flow per band, ANAROCK quarters (closing = opening + launches - sales, ANAROCK's own residual spread by stock)
const quarters=['Q4 2017',...Q([1,2018],[3,2026])],over=[];let sf=0;
for(const geo of C7)for(let i=1;i<quarters.length;i++){const p0=quarters[i-1],p1=quarters[i];
 const S0=sc5.bands.map(b=>get('ANAROCK',M.S,geo,'Quarterly',p0,b[0],b[1])),S1=sc5.bands.map(b=>get('ANAROCK',M.S,geo,'Quarterly',p1,b[0],b[1]));
 const L=sc5.bands.map(b=>get('ANAROCK',M.L,geo,'Quarterly',p1,b[0],b[1])),X=sc5.bands.map(b=>get('ANAROCK',M.X,geo,'Quarterly',p1,b[0],b[1]));
 const t0=S0.reduce((s,r)=>s+r.L,0),res=S1.reduce((s,r)=>s+r.L,0)-t0-L.reduce((s,r)=>s+r.L,0)+X.reduce((s,r)=>s+r.L,0);
 sc5.bands.forEach((b,j)=>{const exp=S0[j].L+L[j].L-X[j].L+res*(t0?S0[j].L/t0:0),dev=t0?Math.abs(S1[j].L-exp)/t0:0;sf++;
  if(dev>0.015){const own=[S0[j],S1[j],L[j]].every(r=>r.N!=='MODELLED BAND ESTIMATE');over.push(`${geo} ${p1} ${b[2]} ${(100*dev).toFixed(1)}%${own?' (printed figures)':''}`);
   assert(own,`stock-flow ${geo} ${p1} ${b[2]}: ${(100*dev).toFixed(2)}% of the opening stock, not explained by printed figures`)}})}
assert(over.length<=12,`stock-flow gaps from printed figures: ${over}`);
// 6. months to sell = unsold stock / sales of the 12 months to that date x 12 (from Q4 2018: the window is inside the model)
let mts=0,mtsMissing=0;
for(const geo of SPEC['ANAROCK budget bands'].geos)for(const b of sc5.bands)for(const p of Q([4,2018],[3,2026])){
 const qs=[p];for(let k=0;k<3;k++){let [q,y]=[+qs.at(-1)[1],+qs.at(-1).slice(3)];qs.push(q===1?`Q4 ${y-1}`:`Q${q-1} ${y}`)}
 const x12=qs.reduce((s,q)=>s+get('ANAROCK',M.X,geo,'Quarterly',q,b[0],b[1]).L,0),st=get('ANAROCK',M.S,geo,'Quarterly',p,b[0],b[1]).L;
 const r=get('ANAROCK',M.MTS,geo,'Quarterly',p,b[0],b[1]);
 if(!r){assert(x12<30||st/x12*12>240,`${geo} ${p} ${b[2]}: months to sell missing (stock ${st}, 12-month sales ${x12})`);mtsMissing++;continue}
 assert(r.M==='months','months to sell unit');assert(Math.abs(r.L-st/x12*12)<=0.06+12*(0.5/x12+2*st/x12**2),`${geo} ${p} ${b[2]}: months to sell ${r.L} vs ${st/x12*12}`);mts++;}
// 7. the gaps that were reported: Q4 launch mixes, Q2 2019 / Q2 2024, annual and half-yearly unsold stock, Bengaluru 2024-2025 shares
for(const geo of C7.concat(['India (Top 7)']))for(const p of ['Q2 2019','Q2 2024',...Y(2018,2025).map(y=>`Q4 ${y}`)])
 for(const b of sc5.bands)assert(get('ANAROCK',M.L,geo,'Quarterly',p,b[0],b[1])&&get('ANAROCK',M.LS,geo,'Quarterly',p,b[0],b[1]),`launch mix ${geo} ${p}`);
for(const y of ['2024','2025']){const ss=kf3.bands.map(b=>get('Knight Frank',M.XS,'Bengaluru','Annual',y,b[0],b[1]));assert(ss.every(Boolean),`Bengaluru KF ${y} annual sales shares`);
 assert(Math.abs(ss.reduce((s,r)=>s+r.L,0)-100)<=1.5,`Bengaluru KF ${y} annual sales shares add to 100 (Knight Frank's printed band counts, within their rounding)`);}
for(const y of Y(2017,2025))for(const b of sc5.bands)assert(get('ANAROCK',M.S,'India (Top 7)','Annual',y,b[0],b[1]),`India annual unsold ${y}`);
for(const p of H([2,2017],[1,2026]))for(const b of sc5.bands)assert(get('ANAROCK',M.S,'India (Top 7)','Half-yearly',p,b[0],b[1]),`India half-year unsold ${p}`);
// ANAROCK's December 2024 city stock mix is printed as shares only (2024 annual report p10): it now has band counts too
for(const geo of ['NCR','Mumbai/MMR','Bengaluru','Hyderabad','Chennai','Kolkata']){const rs=sc5.bands.map(b=>get('ANAROCK',M.S,geo,'Annual','2024',b[0],b[1]));
 assert(rs.every(r=>r&&/^PUBLISHER BAND/.test(r.N)),`${geo} December 2024 stock: printed band counts`);
 const q4=sc5.bands.map(b=>get('ANAROCK',M.S,geo,'Quarterly','Q4 2024',b[0],b[1]));assert(q4.every(r=>/^PUBLISHER BAND/.test(r.N)),`${geo} Q4 2024 stock = the printed December mix`);}
// 8. printed figures stay as printed: ANAROCK's 2019 launch mix (2019 annual round-up p23)
const ay2019=rows.filter(r=>r.sector==='Residential'&&r.B==='Bengaluru'&&r.D==='Annual'&&r.E==='2019'&&r.G==='Launches by budget band'&&r.O==='ANAROCK');
assert.strictEqual(ay2019.length,5,'2019 Bengaluru launch bands: the five printed ANAROCK bands');
assert(ay2019.every(r=>/^ANR_AY_2019 p23 /.test(r.S||'')&&/^ANR_AY_2019 p19/.test(r.T||'')&&/^PUBLISHER BAND/.test(r.N)),'2019 launch bands must cite the 2019 annual round-up');
assert(Math.abs(ay2019.reduce((t,r)=>t+r.L,0)-39930)<=5,'2019 Bengaluru launch bands must add up to the printed 39,930 launches');
// ANAROCK prints no sales split by band: its sales by band are modelled (except printed press-release splits, kept apart)
assert(band.filter(r=>r.O==='ANAROCK'&&r.G==='Sales by budget band').every(r=>r.N==='MODELLED BAND ESTIMATE'),'ANAROCK sales by band are modelled');
const org={};for(const r of band){org[r.N]=(org[r.N]||0)+1}
console.log('PASS band layer:',sets,'band sets complete,',shareSets,'share sets add to 100,',ids,'frequency / geography identities,',sf,'stock-flow band-quarters ('+over.length+' printed-figure gaps),',mts,'months to sell ('+mtsMissing+' left out: <30 units sold or >240 months),','origins',JSON.stringify(org));
