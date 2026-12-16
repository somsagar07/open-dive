import {$,api,esc} from './ui.js';

export function setupPanel(cfg,selected,busy){
  const checks=Object.values(cfg.checks||{});
  const installed=cfg.models.some(m=>m.id!=='rules');
  const panel=document.createElement('section');
  panel.id='local-setup';
  panel.className='card';
  panel.innerHTML=`<div class="check-heading"><div>
    <h2>Try a plan</h2>
    <p>Create a Kyoto folder, save the train time and add a packing task. This uses an empty sandbox and leaves your workspace untouched.</p>
    </div>
    <div class="check-buttons"><select id="check-select" aria-label="Model to check">${cfg.models.map(m=>`<option value="${esc(m.id)}">${esc(m.name)}</option>`).join('')}</select>
    <button class="primary" id="check-start">Preview plan</button></div>
    </div><div id="check-result" role="status" hidden></div>
    <details id="readiness" ${installed?'':'open'}><summary id="check-summary">Setup check · ${checks.filter(c=>c.ready).length} of ${checks.length} ready</summary>
    <ul>${checks.map(c=>`<li><b class="${c.ready?'ok':''}">${c.ready?'Ready':'Setup'}</b> <strong>${esc(c.name)}</strong><span>${esc(c.hint)}</span></li>`).join('')}</ul>
    <p>These checks inspect the installation. The preview runs the selected planner. Neither step takes a screenshot or clicks on your computer.</p>
    </details>`;
  $('#models .listing').before(panel);
  const model=$('#check-select'),button=$('#check-start'),result=$('#check-result');
  model.value=selected.id;
  model.onchange=()=>result.hidden=true;
  button.onclick=async()=>{
    result.hidden=false;
    if(busy()){result.textContent='Stop the current task before checking another plan.';return}
    button.disabled=model.disabled=true;
    result.textContent='Checking the plan… The first model load may take a moment.';
    try{
      const response=await api('check-model',{model:model.value});
      result.innerHTML=`<strong>${response.passed?'Passed · All three changes match':'Plan needs review'}</strong>
      <small>${model.value==='rules'?'Built-in rules':esc(model.selectedOptions[0].textContent)+' · '+Math.round(response.ms)+' ms'}</small>
      <ol>${response.steps.map(s=>`<li>${esc(s)}</li>`).join('')}</ol>${esc(response.error)}`;
    }catch(e){result.textContent=e.message}
    finally{button.disabled=model.disabled=false}
  };
  const local=document.createElement('details');
  local.className='local-provider';
  local.innerHTML=`<summary>Connect a local Chat Completions server</summary>
    <p>From source, start Open Dive with the port your model server uses. If the model can read images, set its exact model ID in OPENDIVE_LOCAL_VISION.</p>
    <code>OPENDIVE_LOCAL_PORT=1234 python -m opendive serve</code>
    <p>Only connect a server you trust. Open Dive connects to 127.0.0.1, but a forwarding service could send your data elsewhere. <a class="text-link" href="https://github.com/somsagar07/open-dive/blob/main/docs/setup.md#local-api" target="_blank" rel="noopener">Setup guide ↗</a></p>`;
  $('#models .setup').append(local);
}
