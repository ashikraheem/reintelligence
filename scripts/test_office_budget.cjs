const fs=require('fs'),vm=require('vm'),assert=require('assert');
const root=process.argv[2],dataFile=process.argv[3],html=fs.readFileSync(root+'/public/index.html','utf8'),rows=JSON.parse(fs.readFileSync(dataFile));
const nodes={};const doc={head:{appendChild(){}},querySelector(){return {insertAdjacentHTML(){}}},body:{insertAdjacentHTML(){}},createElement(){return {style:{}}},querySelectorAll(){return []},getElementById(id){return nodes[id]||(nodes[id]={innerHTML:'',textContent:'',onclick:null,onchange:null})}};
const ctx={document:doc,console,setInterval(){},setTimeout(){},fetch(){},alert(){},prompt(){},Intl};vm.createContext(ctx);
const embedded=[...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(x=>x[1]);vm.runInContext(embedded[0],ctx);
for(const f of ['dashboard_patch.js','office_bands_patch.js'])vm.runInContext(fs.readFileSync(root+'/public/'+f,'utf8'),ctx);
ctx.inputRows=rows;vm.runInContext('DATA=inputRows',ctx);
let successes=0;
for(const geo of ['India (Top 7)','India (Top 8)','Bengaluru','Ahmedabad'])for(const freq of ['Annual','Half-yearly','Quarterly']){
 vm.runInContext(`state.tab='Offices';state.geo=${JSON.stringify(geo)};state.freq=${JSON.stringify(freq)};render()`,ctx);
 let out=nodes.app.innerHTML;assert(out.includes('Office market')&&out.includes('Supply, leasing and vacancy')&&out.includes('id="period"'));assert(out.includes('Source coverage'));successes++;
 for(const measure of ['Launches by budget band','Sales by budget band','Unsold inventory by budget band'])for(const mode of ['Units','Share %']){
 vm.runInContext(`state.tab='Price Bands';state.geo=${JSON.stringify(geo)};state.freq=${JSON.stringify(freq)};state.band=${JSON.stringify(measure)};state.bandMode=${JSON.stringify(mode)};render()`,ctx);
 let h=nodes.app.innerHTML;assert(h.includes('PRICE BAND')&&h.includes('SECONDARY AXIS')&&h.includes('SHOW AS')&&h.includes('id="bandMode"'));assert(h.includes('Units')&&h.includes('Share %'));successes++;
 }
}
vm.runInContext(`state.geo='Bengaluru';state.freq='Annual';state.band='Launches by budget band';state.tab='Price Bands';render()`,ctx);
assert(nodes.app.innerHTML.includes('2017'));vm.runInContext(`state.geo='Bengaluru';state.freq='Half-yearly';state.band='Sales by budget band';render()`,ctx);assert(nodes.app.innerHTML.includes('2019'));
vm.runInContext(`state.geo='Bengaluru';state.freq='Quarterly';state.bandSecondary='Average price (₹/sq ft)';render()`,ctx);assert(nodes.app.innerHTML.includes('not reported at budget-band level'));
console.log('PASS Office + Price Bands:',successes,'render variants; records',rows.length);
