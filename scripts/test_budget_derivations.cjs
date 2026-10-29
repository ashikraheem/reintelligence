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
let absent2019=evalJS("__budgetTest.rows('Residential','Bengaluru','Annual','Launches by budget band','2019')");assert.strictEqual(absent2019.length,0,'Do not invent 2019 launches');
let zeroIndiaHalf=evalJS("__budgetTest.rows('Residential','India (Top 7)','Half-yearly','Launches by budget band')");assert.strictEqual(zeroIndiaHalf.length,0);
let annual=evalJS("__budgetTest.rows('Residential','Bengaluru','Annual','Sales by budget band','2019')");assert(annual.length>=2);
let shares=evalJS("__budgetTest.rows('Residential','Bengaluru','Annual','Sales budget share','2019')");assert(shares.length>=2);assert(Math.abs(shares.reduce((s,r)=>s+r.L,0)-100)<1e-8);
let unsold=evalJS("__budgetTest.rows('Residential','Bengaluru','Quarterly','Unsold inventory by budget band','Q3 2025')");assert(unsold.length>0);
console.log('PASS annual sales derived:',derived.length,'2019 Bengaluru:',annual.length,'band shares:',shares.length,'gap guards: PASS');
