import {$,api,esc,icon,logo,modal,download,toast} from './ui.js';
import {capabilityView} from './capabilities.js';

const suites = {
  sandbox: ['Basics', 'box', 'Run individual requests across five apps. Grading checks the entire workspace after the plan runs.'],
  workflows: ['Workflows', 'task', 'Plan across apps, filter and format data, make decisions and calculate totals. Twelve tasks include follow-up requests. Every turn must pass.'],
  vision: ['Targeting', 'eye', 'Click once on the requested toolbar button, project row action, calendar slot or chart bar.'],
  interactive: ['Interactive', 'screen', 'Book meetings, move mail, edit orders and work through other simulated apps. Each step gets a fresh screen, with six actions per task.'],
  writer: ['Writer', 'note', 'Run four public OSWorld tasks in LibreOffice Writer on an isolated Linux display. Each task is graded against the saved document. This local subset covers one app.']
};
let suite='workflows', active=false, stop=false, chosen, report, config;
const visual = id => ['vision','interactive','writer'].includes(id);
const compatible = () => config.models.filter(m=>m.id!=='rules'&&(!visual(suite)||m.vision));
const storage = () => 'dive-last-run-'+suite+(suite==='writer'?'':'-'+config.suites[suite]);
const ms = value => value>=1000 ? (value/1000).toFixed(2)+' s' : Math.round(value)+' ms';

function metrics(items) {
  const times = items.map(r=>r.ms).sort((a,b)=>a-b);
  const mid=times.length/2;
  return {
    passed:items.filter(r=>r.passed).length,
    median:(times[Math.ceil(mid)-1]+times[Math.floor(mid)])/2,
    p95:times[Math.ceil(times.length*.95)-1]
  };
}

function selectSuite(id) {
  suite=id;
  chosen=new Set(compatible().map(m=>m.id));
  report=JSON.parse(localStorage.getItem(storage())||'null')||(id==='writer'?config.writer:config.reference);
}

export function benchmarks(cfg) {
  if(config!==cfg && !active) {
    config=cfg;
    selectSuite(suite);
  }
  render();
}

function turnList(row) {
  const prompts=row.task.split('\n');
  return prompts.map((prompt,i)=>{
    const start=row.turn_ends?.[i-1]||0;
    const end=row.turn_ends?.[i];
    const label=prompts.length>1?`<small>Request ${i+1} · ${row.timings[i]!=null?ms(row.timings[i]):'Not reached'}</small>`:'';
    return `${label}<p>${esc(prompt)}</p>${end!=null?`<code>${esc(JSON.stringify(row.actions.slice(start,end)))}</code>`:''}`;
  }).join('');
}

async function preview(container, row, i) {
  const action=row.actions[i];
  const steps=row.timings.length;
  container.innerHTML=`<div class="screen-preview"></div>
    <div class="preview-controls">
      <button class="icon" title="Previous step" ${i===0?'disabled':''}>${icon('right')}</button>
      Step ${i+1} of ${steps} · ${ms(row.timings[i])}
      <button class="icon" title="Next step" ${i+1>=steps?'disabled':''}>${icon('right')}</button>
    </div><code>${esc(action?JSON.stringify(action):'Invalid response')}</code>`;
  const frame=container.querySelector('.screen-preview');
  const [previous,next]=container.querySelectorAll('button');
  previous.onclick=()=>preview(container,row,i-1);
  next.onclick=()=>preview(container,row,i+1);
  try {
    const data=await api('preview',{suite:row.suite,index:row.index,history:row.actions.slice(0,i)});
    const image=new Image();
    image.alt='Simulated screen before step '+(i+1);
    image.src='data:image/png;base64,'+data.png;
    frame.append(image);
    if(action?.action==='click'){
      const mark=document.createElement('span');
      mark.className='click-marker';
      mark.style.left=Number(action.x)/10+'%';
      mark.style.top=Number(action.y)/10+'%';
      mark.title='Predicted click';
      frame.append(mark);
    }
  } catch(e) { frame.textContent=e.message; }
}

function inspect(model) {
  const items=model.items;
  const groups=new Map();
  for(const item of items){
    if(!item.group)continue;
    if(!groups.has(item.group))groups.set(item.group,[]);
    groups.get(item.group).push(item);
  }
  const breakdown=Array.from(groups,([name,rows])=>`<small>${esc(name)} <b>${metrics(rows).passed}/${rows.length}</b></small>`).join('');
  modal(model.name,`<div class="case-list">
    <div class="case-summary">${model.passed} of ${items.length} passed · ${ms(model.median)} median · ${ms(model.p95)} p95
      ${model.peak_allocated_mib?`<small>${(model.peak_allocated_mib/1024).toFixed(2)} GiB peak GPU allocation across all suites</small>`:''}
      <div class="breakdown">${breakdown}</div>
    </div>
    ${items.map((r,i)=>`<details class="case" data-case="${i}">
      <summary><span class="outcome ${r.passed?'pass':'fail'}">${r.passed?'Pass':'Fail'}</span>
      <span>${esc(r.group||'Task')} ${r.index+1}<small>${esc(r.failure||r.task.split('\n')[0])}</small></span>
      <small>${ms(r.ms)}</small>${icon('down')}</summary>
      <div class="case-body">
      ${visual(r.suite)?`<p>${esc(r.task)}</p><div class="preview"></div>`:turnList(r)}
      ${r.error?`<p class="fail">${esc(r.error)}</p>`:''}
      ${r.reply?`<code>${esc(r.reply)}</code>`:''}
      </div></details>`).join('')}</div>`);
  const details=$('#modalContent').querySelectorAll('details');
  for(const item of details){
    const container=item.querySelector('.preview');
    if(container)item.ontoggle=()=>{
      if(item.open&&!container.children.length)preview(container,items[Number(item.dataset.case)],0);
    };
  }
  if(details.length)details[0].open=true;
  $('#modal').scrollTop=0;
}

const writerTasks={
 has_page_numbers_in_footers:'Page numbers in the footer',
 compare_font_names:'Font throughout a document',
 is_first_line_centered:'Centered heading',
 contains_page_break:'Blank page'
};
function writerReport(){
  if(!report?.results.length)return '<p class="blank">Waiting for the first four documents…</p>';
  const models=[...new Set(report.results.map(r=>r.model))];
  const rows=models.map(id=>{
    const name=config.models.find(m=>m.id===id)?.name||id.split('/').pop();
    const items=report.results.filter(row=>row.model===id);
    const passed=items.filter(r=>r.score===1).length;
    return `<details class="writer-model">
      <summary><strong>${logo(id)}${esc(name)}</strong><span>${passed} / ${items.length} passed ${icon('down')}</span></summary>
      ${items.map(row=>`<div class="writer-case">
        <span class="outcome ${row.score?'pass':'fail'}">${row.score?'Pass':'Fail'}</span>
        <div>${esc(writerTasks[row.metric]||row.metric)}
          <small>Controller ended with “${esc(row.outcome)}” · ${row.steps} inputs · ${row.repairs} retries</small>
          <small>${esc(row.metric)} · ${row.before} → ${row.score}</small>
        </div>
        <span>${ms(row.inference_ms)}</span></div>`).join('')}
    </details>`;
  });
  return `<div class="card listing">${rows.join('')}</div>
    <p class="footnote">${esc(report.writer)} · ${report.display.join(' × ')} · ${report.step_limit} inputs per document · Times include inference only. Expand a model to compare its stopping reason with the saved document score.</p>`;
}

function render() {
  const available=compatible();
  const writer=suite==='writer';
  const reference=writer?config.writer:config.reference;
  const rows=report?.results.filter(row=>writer||row.suite===suite)||[];
  const results=[];
  for(const m of writer?[]:report?.models||[]){
    const items=rows.filter(r=>r.model===m.id);
    if(items.length)results.push({...m,items,...metrics(items)});
  }
  results.sort((a,b)=>b.passed/b.items.length-a.passed/a.items.length||a.median-b.median);
  const ref=report===reference;
  const total=chosen.size*config.suites[suite];
  const tabs=Object.entries(suites).map(([key,[label,symbol]])=>`<button data-suite="${key}" class="${suite===key?'on':''}" aria-pressed="${suite===key}" ${active?'disabled':''}>${icon(symbol)} ${label} <span>${config.suites[key]}</span></button>`).join('');
  const choices=available.map(m=>`<label><input type="checkbox" value="${esc(m.id)}" ${chosen.has(m.id)?'checked':''} ${active?'disabled':''}>${esc(m.name)}</label>`).join('');
  const help=writer?(config.writerAvailable?
    '<p>The first run downloads hash-checked tasks, documents and grading code. A run finishes four documents per model before moving on.</p>':
    '<p>To run locally, install Xvfb, bubblewrap, LibreOffice Writer and requirements-osworld.txt on Linux, then restart Open Dive.</p>'):'';
  const leaderboard=results.map(m=>{
    const rate=m.passed/m.items.length*100;
    return `<button class="score" data-detail="${esc(m.id)}">
      <strong>${logo(m.id)} ${esc(m.name)}</strong>
      <span><span class="track"><b style="width:${rate}%"></b></span>${Math.round(rate)}%</span>
      <span>${m.passed} / ${m.items.length}</span><span>${ms(m.median)}</span>
      <span class="tail">${ms(m.p95)}</span>${icon('right')}</button>`;
  }).join('');
  $('#benchmarks').innerHTML=`<div class="title"><div><h1>Benchmarks</h1><p>Compare accuracy and response time across local models.</p></div>
    <div class="bench-links"><button class="secondary" id="capabilities" ${active?'disabled':''}>${icon('activity')}Capabilities</button>
    <button class="secondary" id="export" ${rows.length?'':'disabled'}>${icon('download')}Export JSON</button></div></div>
    <div class="card setup">
      <div class="switch">${tabs}</div>
      <p>${suites[suite][2]}</p>${help}
      <div class="choices">${choices||'<a href="#models" class="text-link">Add a compatible model →</a>'}</div>
      <div class="row run">
        <button class="primary" id="run" ${total&&!stop&&(!writer||config.writerAvailable)?'':'disabled'}>${active?icon('stop')+'Stop run':icon('play')+'Run benchmark'}</button>
        <span>${active?(stop?(writer?'Stopping after this model…':'Stopping after this case…'):rows.length+' / '+total+' cases'):(chosen.size+' selected · '+total+' cases')}</span>
        ${active?`<progress max="${total}" value="${rows.length}"></progress>`:''}
        ${available.length&&!active?`<button class="text-link" id="toggleAll">${chosen.size===available.length?'Clear selection':'Select all'}</button>`:''}
      </div>
    </div>
    <div class="result-title"><h2>${active?'Live results':ref?'Reference run':'Last run'}${!active&&report?.partial?' (partial)':''}</h2>
      ${!active&&reference&&localStorage.getItem(storage())?`<select id="view" aria-label="Result set"><option value="reference" ${ref?'selected':''}>Reference run</option><option value="latest" ${!ref?'selected':''}>Last run</option></select>`:''}
    </div>
    ${writer?writerReport():`<div class="card listing">${results.length?`<div class="score headings"><span>Model</span><span>Success rate</span><span>Passed</span><span>Median</span><span class="tail">P95</span></div>${leaderboard}`:`<p class="blank">${active?'Loading the model and running the first case…':'No results for this suite.'}</p>`}</div>
    <p class="footnote">${report?esc(report.device)+' · '+new Date(report.created).toLocaleString()+' · ':''}Times sum inference calls per task, including failures. They exclude model loading. P95 is the 95th percentile. Select a row to inspect individual attempts.</p>`}`;

  $('#capabilities').onclick=()=>capabilityView(config,render);
  if(writer&&$('.writer-model'))$('.writer-model').open=true;
  for(const el of document.querySelectorAll('[data-suite]'))el.onclick=()=>{selectSuite(el.dataset.suite);render()};
  for(const el of document.querySelectorAll('.choices input'))el.onchange=()=>{
    if(el.checked)chosen.add(el.value);else chosen.delete(el.value);
    render();
  };
  if($('#toggleAll'))$('#toggleAll').onclick=()=>{
    chosen=chosen.size===available.length?new Set():new Set(available.map(m=>m.id));
    render();
  };
  $('#run').onclick=()=>{if(active){stop=true;render()}else start()};
  $('#export').onclick=()=>writer?download('open-dive-writer.json',report):download('open-dive-'+suite+'.json',{...report,suites:{[suite]:config.suites[suite]},models:report.models.filter(m=>rows.some(r=>r.model===m.id)),partial:active||!!report.partial,results:rows});
  if($('#view'))$('#view').onchange=e=>{report=e.target.value==='reference'?reference:JSON.parse(localStorage.getItem(storage()));render()};
  for(const el of document.querySelectorAll('[data-detail]'))el.onclick=()=>inspect(results.find(m=>m.id===el.dataset.detail));
}

async function start() {
  const previous=report;
  active=true;
  stop=false;
  report={created:new Date().toISOString(),version:2,device:'Local device',models:compatible().filter(m=>chosen.has(m.id)),results:[]};
  render();
  try {
    for(const m of report.models){
      if(suite==='writer'){
        if(stop)return;
        const next=await api('writer',{model:m.id});
        report={...next,models:report.models,created:report.created,results:[...report.results,...next.results]};
        render();
        continue;
      }
      for(let index=0;index<config.suites[suite];index++){
        if(stop)return;
        const item=await api('evaluate',{model:m.id,suite,index});
        report.results.push(item);
        render();
      }
    }
    toast('Benchmark complete.');
  }catch(e){toast(e.message)}
  finally{
    active=false;
    stop=false;
    if(report.results.length){
      report.partial=report.results.length<report.models.length*config.suites[suite];
      localStorage.setItem(storage(),JSON.stringify(report));
    }else report=previous;
    render();
  }
}
