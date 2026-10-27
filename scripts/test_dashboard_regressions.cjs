const fs=require('fs'),vm=require('vm'),assert=require('assert');
const root=process.argv[2],rows=JSON.parse(fs.readFileSync(process.argv[3],'utf8'));
const html=fs.readFileSync(root+'/public/index.html','utf8');const scripts=[...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(x=>x[1]);
const nodes={};const doc={head:{appendChild(){}},querySelector(){return {insertAdjacentHTML(){}}},body:{insertAdjacentHTML(){}},createElement(){return {style:{}}},querySelectorAll(){return []},getElementById(id){return nodes[id]||(nodes[id]={innerHTML:'',textContent:'',onclick:null,onchange:null})}};
const ctx={document:doc,console,setInterval(){},setTimeout(){},fetch(){},alert(){},prompt(){},Intl};vm.createContext(ctx);vm.runInContext(scripts[0],ctx);vm.runInContext(fs.readFileSync(root+'/public/dashboard_patch.js','utf8'),ctx);ctx.inputRows=rows;vm.runInContext('DATA=inputRows',ctx);
for (let f of ['Annual','Half-yearly','Quarterly']) {
 vm.runInContext(`state.tab='Residential';state.geo='India (Top 7)';state.freq='${f}';render()`,ctx);
 let h=nodes.app.innerHTML;assert(h.includes('id="period"'));assert(h.includes('fill="#80bfc5"'));assert(h.includes('fill="#008f99"'));assert(h.includes('YoY'));assert(h.includes('5-year'));console.log('PASS Residential',f);
}
vm.runInContext("state.geo='Bengaluru';state.freq='Quarterly';state.line='Average price';render()",ctx);
assert(nodes.app.innerHTML.includes('Q4 2024'));assert(nodes.app.innerHTML.includes('Q3 2026'));console.log('PASS Bengaluru price coverage');
for (let mode of ['Level','Index','YoY %','Share of India']) {
 vm.runInContext(`state.tab='City Comparison';state.measure='Sales';state.mode='${mode}';state.freq='Quarterly';render()`,ctx);let h=nodes.app.innerHTML;
 assert(h.includes('optgroup label="Residential"'));assert(h.includes('optgroup label="Office"'));assert(h.includes('Q2 2022'));console.log('PASS City Comparison',mode);
}
console.log('PASS records:',rows.length);
