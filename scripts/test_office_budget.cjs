/* Office + Price Bands render suite (research database v2.6). Renders every geography x frequency x band scheme x line x
   view of the Price Bands page and every geography x frequency of the Office page, and checks the page structure:
   launches and sales as grouped bars, the selected line on the right axis, origin-coded fills, and no blank periods. */
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const root=process.argv[2],dataFile=process.argv[3],html=fs.readFileSync(root+'/public/index.html','utf8'),rows=JSON.parse(fs.readFileSync(dataFile));
const nodes={};const doc={head:{appendChild(){}},querySelector(){return {insertAdjacentHTML(){}}},body:{insertAdjacentHTML(){}},createElement(){return {style:{}}},querySelectorAll(){return []},getElementById(id){return nodes[id]||(nodes[id]={innerHTML:'',textContent:'',onclick:null,onchange:null})}}
const ctx={document:doc,console,setInterval(){},setTimeout(){},fetch(){},alert(){},prompt(){},Intl};vm.createContext(ctx);
const embedded=[...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(x=>x[1]);vm.runInContext(embedded[0],ctx);
for(const f of ['dashboard_patch.js','office_bands_patch.js'])vm.runInContext(fs.readFileSync(root+'/public/'+f,'utf8'),ctx);
ctx.inputRows=rows;vm.runInContext('DATA=inputRows',ctx);
const run=s=>{vm.runInContext(s,ctx);return nodes.app.innerHTML};
const titles=h=>[...h.matchAll(/<title>([\s\S]*?)<\/title>/g)].map(m=>m[1].replace(/&amp;/g,'&').replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&quot;/g,'"').replace(/&#39;/g,"'"));
let office=0,variants=0;
const GEOS=['India (Top 7)','India (Top 8)','NCR','Mumbai/MMR','Bengaluru','Pune','Hyderabad','Chennai','Kolkata','Ahmedabad'];
const FREQS=['Annual','Half-yearly','Quarterly'];
const SCHEMES=['ANAROCK budget bands','Knight Frank ticket sizes','Knight Frank detailed ticket sizes'];
const LINES=['Unsold inventory','Months to sell','Average price'];
for(const geo of GEOS)for(const freq of FREQS){
 let out=run(`state.tab='Offices';state.geo=${JSON.stringify(geo)};state.freq=${JSON.stringify(freq)};render()`);
 if(out.includes('Office market')){assert(out.includes('Supply, leasing and vacancy')&&out.includes('id="period"')&&out.includes('Source coverage'));
  assert(!out.includes('blank quarters are not filled'),'office lead still says quarters are never filled');office++}
}
assert(office>=20,`office variants ${office}`);
// Price Bands: the old metric filter is gone; launches and sales are always both drawn
const expectScheme=(geo,freq,scheme)=>{
 if(scheme==='ANAROCK budget bands')return geo!=='India (Top 8)'&&geo!=='Ahmedabad';
 if(freq==='Quarterly')return false;
 return true;
};
for(const geo of GEOS)for(const freq of FREQS)for(const scheme of SCHEMES)for(const line of LINES)for(const mode of ['Units','Share %']){
 const h=run(`state.tab='Price Bands';state.geo=${JSON.stringify(geo)};state.freq=${JSON.stringify(freq)};state.bandScheme=${JSON.stringify(scheme)};state.bandIdx=0;state.bandLine=${JSON.stringify(line)};state.bandMode=${JSON.stringify(mode)};render()`);
 const shown=vm.runInContext('state.bandScheme',ctx);
 assert(h.includes('GEOGRAPHY')&&h.includes('FREQUENCY')&&h.includes('BAND SCHEME')&&h.includes('PRICE BAND')&&h.includes('SHOW AS')&&h.includes('id="bandMode"')&&h.includes('id="bandLine"'),'filters');
 assert(!h.includes('id="band"')&&!h.includes('SECONDARY AXIS'),'the launches / sales / unsold measure filter must be gone');
 for(const l of LINES)assert(h.includes(`data-value="${l}"`),`line toggle ${l}`);
 assert(vm.runInContext('state.geo',ctx)===geo,`geography ${geo} must stay selectable`);
 if(expectScheme(geo,freq,scheme))assert.strictEqual(shown,scheme,`${geo} ${freq}: ${scheme} should be shown`);
 const anyScheme=SCHEMES.some(s=>expectScheme(geo,freq,s));
 // a frequency no publisher prints for this geography (Ahmedabad / India Top 8 quarters): the page says so and shows half-years
 const eff=anyScheme?freq:'Half-yearly';
 if(!anyScheme)assert(h.includes('No publisher prints')&&h.includes('showing half-yearly figures')&&h.includes('<button class="active" data-value="Half-yearly">'),`${geo} ${freq}: explain and show the half-years`);
 assert(expectScheme(geo,eff,shown),`${geo} ${freq}: fell back to ${shown}`);
 if(shown!==scheme)assert(h.includes(`showing ${shown}`),'fallback must be announced');
 assert(h.includes('fill="#80bfc5"')||h.includes('url(#bhatch8)')||h.includes('url(#bstripe8)'),`${geo} ${freq} ${shown}: launch bars`);
 assert(h.includes('fill="#008f99"')||h.includes('url(#bhatch9)')||h.includes('url(#bstripe9)'),`${geo} ${freq} ${shown}: sales bars`);
 assert(h.includes('<polyline'),`${geo} ${freq} ${shown} ${line}: the line must be drawn`);
 assert(h.includes('class="mixchart"'),'band mix panel');
 const m=h.match(/(\d+) periods · launch and sales bars: (\d+) printed, (\d+) derived, (\d+) modelled/);assert(m,'origin count line');
 const [np,a,b,c]=m.slice(1).map(Number),z=Number((h.match(/(\d+) bar\(s\) where nothing was launched or sold/)||[0,0])[1]);assert.strictEqual(a+b+c+z,2*np,`${geo} ${freq} ${shown}: every period has both a launch and a sales bar (${a}+${b}+${c} vs ${2*np})`);
 assert(!/period\(s\) without a bar/.test(h),`${geo} ${freq} ${shown}: no period may be without a bar`);
 if(line==='Unsold inventory')assert(!/without a line point/.test(h),`${geo} ${freq} ${shown}: unsold stock must exist for every period`);
 const t=titles(h);assert(t.length>0&&t.every(x=>/Origin: (Printed|Derived|Modelled) \(/.test(x)&&/Source: /.test(x)),'every mark has a tooltip with origin and source');
 variants++;
}
// specific coverage the user asked about
let h=run(`state.tab='Price Bands';state.geo='Bengaluru';state.freq='Annual';state.bandScheme='Knight Frank ticket sizes';state.bandMode='Share %';state.bandLine='Unsold inventory';render()`);
for(const y of ['2018','2019','2024','2025'])assert(titles(h).some(x=>x.startsWith('SALES')&&x.includes(`Bengaluru · ${y} ·`)),`Bengaluru KF annual sales share ${y}`);
h=run(`state.geo='India (Top 7)';state.freq='Annual';state.bandScheme='ANAROCK budget bands';state.bandMode='Units';render()`);
for(const y of ['2018','2019','2020','2021','2022','2023','2024','2025'])assert(titles(h).some(x=>x.startsWith('UNSOLD INVENTORY')&&x.includes(`India (Top 7) · ${y} ·`)),`India annual unsold stock ${y}`);
h=run(`state.geo='India (Top 7)';state.freq='Half-yearly';state.bandScheme='ANAROCK budget bands';render()`);
for(const p of ['H1 2018','H2 2019','H1 2020','H2 2022','H1 2023','H2 2025'])assert(titles(h).some(x=>x.startsWith('UNSOLD INVENTORY')&&x.includes(`India (Top 7) · ${p} ·`)),`India half-year unsold stock ${p}`);
h=run(`state.geo='Bengaluru';state.freq='Quarterly';state.bandScheme='ANAROCK budget bands';render()`);
for(const p of ['Q4 2018','Q2 2019','Q4 2019','Q2 2020','Q4 2023','Q2 2024','Q4 2024','Q4 2025','Q3 2026'])assert(titles(h).some(x=>x.startsWith('LAUNCHES')&&x.includes(`Bengaluru · ${p} ·`)),`Bengaluru launch band ${p}`);
h=run(`state.bandLine='Months to sell';render()`);assert(titles(h).some(x=>x.startsWith('MONTHS TO SELL')),'months to sell line');
h=run(`state.bandLine='Average price';render()`);assert(h.includes('no publisher prints price by band')&&titles(h).some(x=>x.startsWith('AVERAGE PRICE · CITY AVERAGE')),'price line is the city average');
h=run(`state.geo='Ahmedabad';state.freq='Quarterly';state.bandScheme='ANAROCK budget bands';render()`);assert(h.includes('No publisher prints quarterly band figures for Ahmedabad')&&h.includes('showing half-yearly figures'));assert.strictEqual(vm.runInContext('state.freq',ctx),'Quarterly','the other tabs keep the chosen frequency');
h=run(`state.geo='Ahmedabad';state.freq='Half-yearly';state.bandScheme='ANAROCK budget bands';render()`);assert(h.includes('showing Knight Frank ticket sizes'));
h=run(`state.geo='NCR';state.freq='Half-yearly';state.bandScheme='Knight Frank detailed ticket sizes';state.bandIdx=7;state.bandMode='Units';state.bandLine='Unsold inventory';render()`);
assert(h.includes('&gt; ₹50 cr')||h.includes('> ₹50 cr'),'detailed scheme: top band selectable');assert(/H2 2023|H1 2024/.test(h),'detailed scheme starts from its first printed half-year');
console.log('PASS Office + Price Bands:',office,'office and',variants,'price-band render variants; records',rows.length);
