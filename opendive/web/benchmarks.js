import {$,api,esc,icon,logo,modal,download,toast} from './ui.js';

let suite='sandbox',active=false,stop=false,chosen,report,config;
const storage='dive-last-run';
function median(values){
 const sorted=values.filter(Number.isFinite).sort((a,b)=>a-b);
 if(!sorted.length)return '—';
 const mid=sorted.length/2;
 return Math.round((sorted[Math.ceil(mid)-1]+sorted[Math.floor(mid)])/2)+' ms';
}
const compatible=()=>config.models.filter(m=>m.id!=='rules'&&(suite!=='vision'||m.vision));
function eligible(){
 chosen=new Set(compatible().map(m=>m.id));
}
export function benchmarks(cfg){
 config=cfg;
 if(!chosen)eligible();
 if(!report)report=JSON.parse(localStorage.getItem(storage)||'null')||cfg.reference;
 render();
}
function render(){
 const available=compatible();
 const rows=report?.results.filter(row=>row.suite===suite)||[];
 const results=report?.models.map(m=>{
    const items=rows.filter(r=>r.model===m.id);
    return {...m,items,passed:items.filter(r=>r.passed).length};
 }).filter(m=>m.items.length).sort((a,b)=>b.passed/b.items.length-a.passed/a.items.length)||[];
 const ref=report===config.reference;
 const total=chosen.size*config.suites[suite];
 $('#benchmarks').innerHTML=`<div class="title"><div><h1>Benchmarks</h1><p>Compare task success and response time on this computer.</p></div>
 <button class="secondary" id="export" ${rows.length?'':'disabled'}>${icon('download')}Export JSON</button></div>
 <div class="card setup">
 <div class="switch"><button data-suite="sandbox" class="${suite==='sandbox'?'on':''}" ${active?'disabled':''}>${icon('box')}Sandbox tasks</button><button data-suite="vision" class="${suite==='vision'?'on':''}" ${active?'disabled':''}>${icon('eye')}Visual targeting</button></div>
 <p>${suite==='sandbox'?'10 requests across five apps. Each plan runs in a fresh sandbox and is graded against the expected final state.':'6 synthetic screenshots. Each predicted click must land inside the requested button. No actual input is sent.'}</p>
 <div class="choices">${available.map(m=>`<label><input type="checkbox" value="${esc(m.id)}" ${chosen.has(m.id)?'checked':''} ${active?'disabled':''}>${esc(m.name)}</label>`).join('')||'<a href="#models" class="text-link">Add a compatible model →</a>'}</div>
 <div class="row run"><button class="primary" id="run" ${total?'':'disabled'}>${active?icon('stop')+'Stop run':icon('play')+'Run benchmark'}</button>
 <span>${active?(stop?'Stopping after this case…':rows.length+' / '+total+' cases'):(chosen.size+' selected · '+total+' cases')}</span>
 ${active?`<progress max="${total}" value="${rows.length}"></progress>`:''}</div></div>
 <div class="result-title"><h2>${active?'Live results':ref?'Reference run':'Last run'}</h2>
 ${!active&&config.reference&&localStorage.getItem(storage)?`<select id="view" aria-label="Result set"><option value="reference" ${ref?'selected':''}>Reference run</option>${localStorage.getItem(storage)?`<option value="latest" ${!ref?'selected':''}>Last run</option>`:''}</select>`:''}</div>
 <div class="card listing">${results.length?`<div class="score headings"><span>Model</span><span>Success rate</span><span>Passed</span><span>Median time</span></div>
 ${results.map(m=>`<button class="score" data-detail="${esc(m.id)}"><strong>${logo(m.id)} ${esc(m.name)}</strong><span><span class="track"><b style="width:${m.passed/m.items.length*100}%"></b></span>${Math.round(m.passed/m.items.length*100)}%</span><span>${m.passed} / ${m.items.length}</span><span>${median(m.items.map(r=>r.ms))}</span>${icon('right')}</button>`).join('')}`:`<p class="blank">${active?'Loading the model and running the first case…':'No results for this suite in this run.'}</p>`}</div>
 <p class="footnote">${report?esc(report.device)+' · '+new Date(report.created).toLocaleString()+' · ':''}Median inference time excludes weight loading. Select a row to inspect each response. These small Open Dive tests measure only the tasks shown.</p>`;
 for(const el of document.querySelectorAll('[data-suite]'))el.onclick=()=>{suite=el.dataset.suite;eligible();render()};
 for(const el of document.querySelectorAll('.choices input'))el.onchange=()=>{if(el.checked)chosen.add(el.value);else chosen.delete(el.value);render()};
 $('#run').onclick=()=>{if(active){stop=true;render()}else start()};
 $('#export').onclick=()=>download('open-dive-'+suite+'.json',{...report,results:rows});
 if($('#view'))$('#view').onchange=e=>{report=e.target.value==='reference'?config.reference:JSON.parse(localStorage.getItem(storage));render()};
 for(const el of document.querySelectorAll('[data-detail]'))el.onclick=()=>{
    const m=results.find(m=>m.id===el.dataset.detail);
    modal(m.name, m.items.map(r=>`<div class="case"><strong class="${r.passed?'pass':'fail'}">${r.passed?'Pass':'Fail'}</strong> · ${r.ms} ms<p>${esc(r.task)}</p><code>${esc(r.reply||JSON.stringify(r.actions))}</code>${r.error?`<small>${esc(r.error)}</small>`:''}</div>`).join(''));
 };
}
async function start(){
 const previous=report;
 active=true;stop=false;
 report={created:new Date().toISOString(),version:1,device:'Local device',models:compatible().filter(m=>chosen.has(m.id)),results:[]};
 render();
 try{
   for(const m of report.models){
     for(let index=0;index<config.suites[suite];index++){
       if(stop)return;
       const item=await api('evaluate',{model:m.id,suite,index});
       report.results.push(item);render();
     }
   }
   toast('Benchmark complete.');
 }catch(e){toast(e.message)}
 finally{
   active=false;
   if(report.results.length)localStorage.setItem(storage,JSON.stringify(report));else report=previous;
   render();
 }
}
