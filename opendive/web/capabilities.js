import {$,api,download,esc,icon,logo,toast} from './ui.js';

const time=ms=>ms>=1000?(ms/1000).toFixed(2)+' s':Math.round(ms)+' ms';

export function capabilityView(config, back){
  let group=0, running=false, cancel=false;
  const root=$('#benchmarks');
  const saved=JSON.parse(localStorage.getItem('dive-capabilities-v1')||'{}');
  const installed=config.models.filter(m=>m.id!=='rules');
  const samples=config.capabilities;
  root.innerHTML=`<div class="title"><div><h1>Capability tests</h1><p>Four focused cases per group. These are separate from the main leaderboard.</p></div>
    <button class="secondary" id="back-suites">← All suites</button></div>
    <div class="card setup" id="cap-view">
      <div class="cap-options"><label>Capability<select id="cap-group">${config.groups.map((name,i)=>`<option value="${i}">${esc(name)}</option>`).join('')}</select></label>
      <label>Local model<select id="cap-model"></select></label>
      <button class="primary" id="cap-run">Run 4 cases</button></div>
      <p id="cap-info"></p><span id="cap-progress" role="status"></span>
    </div>
    <div id="cap-mine"></div><h2 class="cap-heading">Reference results</h2>
    <div class="card listing" id="cap-reference"></div>
    <p class="footnote">Click a model to see the expected outcome and recorded response. Timings sum model inference, including failed decisions. Vision cases use synthetic screens. No desktop permissions are needed.</p>`;
  const view=$('#cap-view'),select=$('#cap-model'),choose=$('#cap-group'),run=$('#cap-run');
  function listing(data){
    const scores=data.models.map(model=>{
      const rows=data.results.filter(row=>row.group===config.groups[group]&&row.model===model.id);
      const values=rows.map(r=>r.ms).sort((a,b)=>a-b);
      const n=values.length;
      return {model,rows,passed:rows.filter(r=>r.passed).length,median:(values[Math.floor(n/2)]+values[Math.ceil(n/2)-1])/2};
    }).filter(s=>s.rows.length).sort((a,b)=>b.passed-a.passed||a.median-b.median);
    return scores.map(({model,rows,passed,median})=>`<details class="cap-score"><summary>
      <strong>${logo(model.id)} ${esc(model.name)}</strong><b>${passed} / ${rows.length}</b><span>${time(median)} median</span>${icon('down')}</summary>
      ${rows.map(row=>`<div class="cap-row">
        <div><span class="outcome ${row.passed?'pass':'fail'}">${row.passed?'Pass':'Fail'}</span> ${time(row.ms)}</div>
        ${row.context?`<small>Context · ${esc(row.context.join(' · '))}</small>`:''}
        <p>${esc(row.task)}</p><small>Expected · ${esc(JSON.stringify(row.expected))}</small>
        <code>${esc(JSON.stringify(row.steps))}</code>${row.error?`<p>${esc(row.error)}</p>`:''}
      </div>`).join('')}</details>`).join('')||'<p class="blank">No measured attempts yet.</p>';
  }
  function mine(){
    const data=saved[group];
    $('#cap-mine').innerHTML=data?`<div class="result-title"><h2>Last local run${data.results.length<4?' (partial)':''}</h2><button class="secondary" id="cap-export">Export JSON</button></div><div class="card listing">${listing(data)}</div>`:'';
    if(data)$('#cap-export').onclick=()=>download('open-dive-capabilities.json',data);
  }
  function update(){
    group=Number(choose.value);
    const choices=installed.filter(m=>group<config.textGroups||m.vision);
    select.innerHTML=choices.map(m=>`<option value="${esc(m.id)}">${esc(m.name)}</option>`).join('');
    run.disabled=select.disabled=!choices.length;
    $('#cap-info').textContent=choices.length?(group<config.textGroups?'Uses sandbox data and a fixed request history.':'Uses a simulated screen. Install Pillow when running from source.'):'Install a compatible local model to run this group.';
    $('#cap-progress').textContent='';
    $('#cap-reference').innerHTML=samples?listing(samples):'No reference available.';
    mine();
  }
  $('#back-suites').onclick=()=>{cancel=true;back()};
  choose.onchange=update;
  run.onclick=async()=>{
    if(running){cancel=true;run.disabled=true;return}
    running=true;cancel=false;
    run.textContent='Stop after case';choose.disabled=select.disabled=true;
    const model=installed.find(m=>m.id===select.value);
    const report={version:1,created:new Date().toISOString(),models:[model],results:[]};
    try{
      for(let i=0;i<4&&!cancel&&view.isConnected;i++){
        $('#cap-progress').textContent='Running case '+(i+1)+' of 4';
        const row=await api('evaluate',{suite:'capabilities',index:4*group+i,model:model.id});
        report.results.push(row);saved[group]=report;
        localStorage.setItem('dive-capabilities-v1',JSON.stringify(saved));
        if(view.isConnected)mine();
      }
    }catch(e){toast(e.message)}
    finally{
      running=false;run.disabled=choose.disabled=select.disabled=false;run.textContent='Run 4 cases';
      if(view.isConnected)$('#cap-progress').textContent=report.results.length+' of 4 completed';
    }
  };
  update();
}
