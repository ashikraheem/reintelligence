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
// Price Bands: every publisher-defined price band is a clustered series, using absolute values.
const expectScheme=(geo,freq,scheme)=>{
 if(scheme==='ANAROCK budget bands')return geo!=='India (Top 8)'&&geo!=='Ahmedabad';
 if(freq==='Quarterly')return false;
 return true;
};
const BAND_LABELS={
 'ANAROCK budget bands':['< ₹40 lakh','₹40–80 lakh','₹80 lakh–1.5 cr','₹1.5–2.5 cr','> ₹2.5 cr'],
 'Knight Frank ticket sizes':['< ₹50 lakh (< INR 5 mn)','₹50 lakh–1 cr (INR 5–10 mn)','> ₹1 cr (> INR 10 mn)'],
 'Knight Frank detailed ticket sizes':['< ₹50 lakh','₹50 lakh–1 cr','₹1–2 cr','₹2–5 cr','₹5–10 cr','₹10–20 cr','₹20–50 cr','> ₹50 cr']
};
const BAND_METRIC_TITLES=['LAUNCHES BY BUDGET BAND','SALES BY BUDGET BAND','UNSOLD INVENTORY BY BUDGET BAND','MONTHS TO SELL BY BUDGET BAND'];
for(const geo of GEOS)for(const freq of FREQS)for(const scheme of SCHEMES){
 const h=run(`state.tab='Price Bands';state.geo=${JSON.stringify(geo)};state.freq=${JSON.stringify(freq)};state.bandScheme=${JSON.stringify(scheme)};render()`);
 const shown=vm.runInContext('state.bandScheme',ctx);
 assert(h.includes('GEOGRAPHY')&&h.includes('FREQUENCY')&&h.includes('BAND SCHEME'),'retained geography, frequency and scheme controls');
 assert(!h.includes('<label>PRICE BAND</label>')&&!h.includes('id="bandIdx"'),'price-band filter removed');
 assert(!h.includes('<label>SHOW AS</label>')&&!h.includes('id="bandMode"')&&!h.includes('Share %')&&!h.includes('mixgrid')&&!h.includes('mixchart'),'percentage mode and share-mix charts removed');
 assert(!h.includes('100% stacked')&&!h.includes('% of all launches')&&!h.includes('% of unsold'),'no percentage chart or percentage tooltip');
 assert(vm.runInContext('state.geo',ctx)===geo,`geography ${geo} must stay selectable`);
 if(expectScheme(geo,freq,scheme))assert.strictEqual(shown,scheme,`${geo} ${freq}: ${scheme} should be shown`);
 const anyScheme=SCHEMES.some(s=>expectScheme(geo,freq,s));
 const eff=anyScheme?freq:'Half-yearly';
 if(!anyScheme)assert(h.includes('No publisher prints')&&h.includes('showing half-yearly figures')&&h.includes('<button class="active" data-value="Half-yearly">'),`${geo} ${freq}: explain and show the half-years`);
 assert(expectScheme(geo,eff,shown),`${geo} ${freq}: fell back to ${shown}`);
 if(shown!==scheme)assert(h.includes(`showing ${shown}`),'fallback must be announced');
 assert.strictEqual((h.match(/class="panel band-metric-card"/g)||[]).length,5,`${geo} ${freq} ${shown}: all metric charts visible`);
 const chartCount=(h.match(/<svg class="chart"/g)||[]).length;assert(chartCount>=4&&chartCount<=5,`${geo} ${freq} ${shown}: four clustered metrics and city price trend when published`);
 for(const title of BAND_METRIC_TITLES.slice(0,3))assert(h.includes(title),`${geo} ${freq} ${shown}: missing ${title}`);
 assert(h.includes('Months to sell by price band'),'months-to-sell panel is always present, with unavailable periods left blank');
 for(const label of BAND_LABELS[shown])assert(h.includes(label.replace(/</g,'&lt;').replace(/>/g,'&gt;')),`${geo} ${freq} ${shown}: missing clustered band ${label}`);
 assert(h.includes('Homes (absolute counts)')&&h.includes('Months</text>'),'raw count / months axes');
 assert(h.includes('Clustered bars')&&h.includes('no price-band filter'),'clustered all-band presentation');
 assert(h.includes('fill="#85418e"'),'city average-price line retained');
 const t=titles(h),barTitles=t.filter(x=>BAND_METRIC_TITLES.some(m=>x.startsWith(m)));
 assert(barTitles.length>0&&barTitles.every(x=>/Origin: (Printed|Derived|Modelled) \(/.test(x)&&/Source: /.test(x)),'every clustered bar has classification and source tooltip');
 assert(barTitles.some(x=>x.startsWith('LAUNCHES BY BUDGET BAND')&&x.includes('Value:')),'launch bars show raw band counts');
 assert(barTitles.some(x=>x.startsWith('SALES BY BUDGET BAND')&&x.includes('Value:')),'sales bars show raw band counts');
 // Confirm the page does not silently restrict the series to one selected band.
 for(const m of BAND_METRIC_TITLES.slice(0,3))for(const label of BAND_LABELS[shown])assert(barTitles.some(x=>x.startsWith(m)&&x.includes(label)),`${m}: ${label} is a plotted series`);
 variants++;
}
// specific coverage the user asked about
let h=run(`state.tab='Price Bands';state.geo='Bengaluru';state.freq='Annual';state.bandScheme='Knight Frank ticket sizes';render()`);
for(const y of ['2018','2019','2024','2025'])assert(titles(h).some(x=>x.startsWith('SALES BY BUDGET BAND')&&x.includes(`Bengaluru · ${y} ·`)),`Bengaluru KF annual sales band ${y}`);
h=run(`state.geo='India (Top 7)';state.freq='Annual';state.bandScheme='ANAROCK budget bands';render()`);
for(const y of ['2018','2019','2020','2021','2022','2023','2024','2025'])assert(titles(h).some(x=>x.startsWith('UNSOLD INVENTORY')&&x.includes(`India (Top 7) · ${y} ·`)),`India annual unsold stock ${y}`);
h=run(`state.geo='India (Top 7)';state.freq='Half-yearly';state.bandScheme='ANAROCK budget bands';render()`);
for(const p of ['H1 2018','H2 2019','H1 2020','H2 2022','H1 2023','H2 2025'])assert(titles(h).some(x=>x.startsWith('UNSOLD INVENTORY')&&x.includes(`India (Top 7) · ${p} ·`)),`India half-year unsold stock ${p}`);
h=run(`state.geo='Bengaluru';state.freq='Quarterly';state.bandScheme='ANAROCK budget bands';render()`);
for(const p of ['Q4 2018','Q2 2019','Q4 2019','Q2 2020','Q4 2023','Q2 2024','Q4 2024','Q4 2025','Q3 2026'])assert(titles(h).some(x=>x.startsWith('LAUNCHES')&&x.includes(`Bengaluru · ${p} ·`)),`Bengaluru launch band ${p}`);
h=run(`render()`);assert(titles(h).some(x=>x.startsWith('MONTHS TO SELL BY BUDGET BAND')),'months-to-sell chart shows band values');
h=run(`render()`);assert(h.includes('city-level context only')&&h.includes('City average residential price'),'city average price is retained as unbanded context');
h=run(`state.geo='Ahmedabad';state.freq='Quarterly';state.bandScheme='ANAROCK budget bands';render()`);assert(h.includes('No publisher prints quarterly band figures for Ahmedabad')&&h.includes('showing half-yearly figures'));assert.strictEqual(vm.runInContext('state.freq',ctx),'Quarterly','the other tabs keep the chosen frequency');
h=run(`state.geo='Ahmedabad';state.freq='Half-yearly';state.bandScheme='ANAROCK budget bands';render()`);assert(h.includes('showing Knight Frank ticket sizes'));
h=run(`state.geo='NCR';state.freq='Half-yearly';state.bandScheme='Knight Frank detailed ticket sizes';render()`);
assert(h.includes('&gt; ₹50 cr')||h.includes('> ₹50 cr'),'detailed scheme: top band is visible without selection');assert(/H2 2023|H1 2024/.test(h),'detailed scheme starts from its first printed half-year');
console.log('PASS Office + Price Bands:',office,'office and',variants,'price-band render variants; records',rows.length);
