const fs=require('fs'),vm=require('vm'),assert=require('assert');
const root=process.argv[2]||'.',rows=JSON.parse(fs.readFileSync(process.argv[3]));
const html=fs.readFileSync(root+'/public/index.html','utf8');
const nodes={};const doc={head:{appendChild(){}},querySelector(){return {insertAdjacentHTML(){}}},body:{insertAdjacentHTML(){}},createElement(){return {style:{}}},querySelectorAll(){return []},getElementById(id){return nodes[id]||(nodes[id]={innerHTML:''})}};
const ctx={document:doc,console,setInterval(){},setTimeout(){},fetch(){},alert(){},prompt(){},Intl};vm.createContext(ctx);
vm.runInContext([...html.matchAll(/<script>([\s\S]*?)<\/script>/g)][0][1],ctx);
for(const f of ['dashboard_patch.js','office_bands_patch.js']){let code=fs.readFileSync(root+'/public/'+f,'utf8');if(f==='office_bands_patch.js')code=code.replace(/\}\)\(\);\s*$/, 'globalThis.__budgetTest={derivedAnnualSales,derivedAnnualShares,rows};})();');vm.runInContext(code,ctx);}
ctx.sourceRows=rows;vm.runInContext('DATA=sourceRows',ctx);
const evalJS=s=>vm.runInContext(s,ctx);
let derived=evalJS('__budgetTest.derivedAnnualSales()');assert(derived.length>200,'annual sales should contain H1+H2 matches');
assert(derived.every(r=>r.N.includes('EXACT PERIOD AGGREGATION')&&r.P.includes('H1 + H2')&&r.U.includes('source records')));
for(const r of derived){const ids=r.A.split('|'),first=rows.find(x=>x.A===ids.slice(1,ids.length/2+1).join('|')); /* verify via source ids in caveat instead */
 const z=r.U.match(/: (.+) and (.+)\. Original/);assert(z,r.A);let a=rows.find(x=>x.A===z[1]),b=rows.find(x=>x.A===z[2]);assert(a&&b,`missing inputs ${r.A}`);assert.strictEqual(r.L,a.L+b.L);assert.strictEqual(a.B,b.B);assert.strictEqual(a.I,b.I);assert.strictEqual(a.O,b.O);assert.strictEqual(a.M,b.M);}
let zeroQuarter=evalJS("__budgetTest.rows('Residential','Bengaluru','Quarterly','Launches by budget band','Q1 2018')");assert.strictEqual(zeroQuarter.length,0,'Do not manufacture 2018 quarters');
/* v2.5: the 2019 launch mix is printed in ANAROCK's 2019 annual round-up (p23); every 2019 band row must come from it, and the
   band counts must add up to the printed 2019 launches (share x total, rounded) - nothing estimated. */
let ay2019=evalJS("__budgetTest.rows('Residential','Bengaluru','Annual','Launches by budget band','2019')");
assert.strictEqual(ay2019.length,5,'2019 Bengaluru launch bands: the five printed ANAROCK bands');
assert(ay2019.every(r=>/^ANR_AY_2019 p23 /.test(r.S||'')&&/^ANR_AY_2019 p19/.test(r.T||'')),'2019 launch bands must cite the 2019 annual round-up');
assert(Math.abs(ay2019.reduce((t,r)=>t+r.L,0)-39930)<=5,'2019 Bengaluru launch bands must add up to the printed 39,930 launches');
let indiaHalf=evalJS("__budgetTest.rows('Residential','India (Top 7)','Half-yearly','Launches by budget band')");
/* ANAROCK publishes the launch mix quarterly: a half-year band row must be the two printed quarters added (never a split or an estimate). */
for(const r of indiaHalf){assert(/^Sum of the two published quarters/.test(r.P||''),`half-year launch band is not a sum of printed quarters: ${r.A}`);
 const m=String(r.E).match(/^H([12]) (\d{4})$/);assert(m,r.A);const qs=[2*m[1]-1,2*m[1]].map(q=>`Q${q} ${m[2]}`);
 const parts=qs.map(q=>rows.filter(x=>x.sector==='Residential'&&x.B===r.B&&x.G===r.G&&x.O===r.O&&x.E===q&&x.H==='Budget / ticket-size'));
 assert(parts.every(p=>p.length>0),`printed quarter missing for ${r.A}`);
 const sum=parts.map(p=>(p.find(x=>x.I===r.I)||{L:0}).L).reduce((a,b)=>a+b,0);assert(Math.abs(sum-r.L)<=1.01,`${r.A}: ${r.L} != ${sum}`);}
let annual=evalJS("__budgetTest.rows('Residential','Bengaluru','Annual','Sales by budget band','2019')");assert(annual.length>=2);
let shares=evalJS("__budgetTest.rows('Residential','Bengaluru','Annual','Sales budget share','2019')");assert(shares.length>=2);assert(Math.abs(shares.reduce((s,r)=>s+r.L,0)-100)<1e-8);
let unsold=evalJS("__budgetTest.rows('Residential','Bengaluru','Quarterly','Unsold inventory by budget band','Q3 2025')");assert(unsold.length>0);
console.log('PASS half-year launch bands = sum of printed quarters:',indiaHalf.length,'annual sales derived:',derived.length,'2019 Bengaluru sales:',annual.length,'2019 Bengaluru launch bands (printed):',ay2019.length,'band shares:',shares.length,'gap guards: PASS');
