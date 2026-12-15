import {$,api,close,download,esc,icon,logo,modal,toast} from './ui.js';

const storage='open-dive-routines-1';
const verbs={open:'Open',close:'Close',folder:'New folder',note:'Save note',task:'Add task',
  complete:'Complete task',reopen:'Reopen task',calculate:'Calculate',wallpaper:'Set wallpaper'};
const phrases={open:'Open',close:'Show',folder:'Create a folder named',note:'Save a note saying',
  task:'Add a task called',complete:'Complete the task',reopen:'Reopen the task',calculate:'Calculate',wallpaper:'Set wallpaper to'};
const types={open:'screen',close:'x',folder:'folder',note:'note',task:'task',complete:'check',
  reopen:'undo',calculate:'calc',wallpaper:'sun'};
const items={app:'Open app',folders:'Folders',tasks:'Tasks',notes:'Notes',expression:'Calculation',result:'Result',wallpaper:'Wallpaper'};
const back=`<button id="routine-back">← All routines</button>`;
const errorArea='<p id="routine-error" role="alert"></p>';
const displayError=e=>{if($('#routine-error'))$('#routine-error').textContent=e.message};
const describe=steps=>steps.map(([v,value])=>v==='close'?'Show desktop':phrases[v]+' '+value).join(', then ');
const inspect=routine=>api('routine/inspect',{routine});
const rendered=(value)=>esc(typeof value==='string'?value:JSON.stringify(value));
function read(){
  const db=JSON.parse(localStorage.getItem(storage)||'[]');
  if(!Array.isArray(db))throw new Error('Cannot open this browser’s routines.');
  return db;
}

export function routines(config,host,recorded){
  const root=$('#routines');
  // Use a fresh container each visit so old async replies cannot target another task.
  const view=document.createElement('div');
  root.replaceChildren(view);
  const active=()=>view.isConnected&&!root.hidden;

  function gallery(){
    view.innerHTML=`<div class="title"><div><h1>Routines</h1><p>Show Open Dive a task once. Replay it with new inputs or test your models.</p></div>
      <div class="r-actions"><button class="secondary" id="routine-import">${icon('up')}Import JSON</button>
      <input type="file" id="routine-file" accept=".json,application/json" hidden>
      <button class="primary" id="teach-start"><span class="r-dot"></span>Teach a routine</button></div></div>
      ${errorArea}<div id="r-saved"></div>
      <div class="r-heading"><h2>Starter routines</h2><small>Sandbox only</small></div>
      <div class="r-grid" id="r-starters"></div>
      <section class="r-info card"><span class="r-icon">${icon('layers')}</span><div><h3>What gets recorded?</h3>
        <p>Teach captures up to 10 sandbox actions, including text saved in notes or tasks. Undo removes a step. Replace private details with inputs before you save. Only saved routines stay in this browser.</p></div></section>`;
    $('#teach-start').onclick=host.startTeaching;
    $('#routine-import').onclick=()=>$('#routine-file').click();
    $('#routine-file').onchange=async e=>{
      const file=e.target.files[0];
      e.target.value='';
      if(!file)return;
      try{
        if(file.size>32768)throw new Error('Choose a routine file smaller than 32 KiB.');
        const info=await inspect(JSON.parse(await file.text()));
        if(active()&&e.target.isConnected)editor(info.routine);
      }catch(err){if(e.target.isConnected)displayError(err)}
    };
    function tile(obj,index,starter){
      const target=document.createElement('button');
      target.className='card routine-tile';
      const apps=[...new Set(obj.steps.map(([verb])=>types[verb]))];
      target.innerHTML=`<span class="r-icons">${apps.slice(0,4).map(i=>`<span class="r-icon ${i}">${icon(i)}</span>`).join('')}</span>
        <strong>${esc(obj.name)}</strong>
        <span class="r-summary">${esc(obj.request).replace(/{{([a-z][a-z0-9_]*)}}/g,'<em>$1</em>')}</span>
        <span class="r-meta"><span>${obj.steps.length} step${obj.steps.length===1?'':'s'}${starter?' · 4 examples':''}</span>${icon('right')}</span>`;
      target.onclick=()=>detail(obj,index,starter).catch(displayError);
      return target;
    }
    config.routines.forEach(item=>$('#r-starters').append(tile(item.routine,null,item)));
    try{
      const saved=read();
      if(saved.length){
        $('#r-saved').innerHTML=`<div class="r-heading"><h2>My routines</h2><small>Stored on this device</small></div><div class="r-grid"></div>`;
        saved.forEach((item,i)=>$('#r-saved .r-grid').append(tile(item,i,null)));
      }
    }catch(err){displayError(err)}
  }

  function editor(draft,index=null){
    const obj=structuredClone(draft);
    view.innerHTML=`${back}<div class="title"><div><h1>${index===null?'Save a routine':'Edit routine'}</h1>
      <p>Replace names and other details with inputs like <code>{{project}}</code>.</p></div></div>
      <section class="card r-box">
        <label>Routine name<input id="routine-name" maxlength="70" value="${esc(obj.name)}" placeholder="For example, start a project"></label>
        <label>Request for the model<textarea id="routine-request" rows="3" maxlength="800">${esc(obj.request)}</textarea></label>
        <div class="r-heading"><h2>Steps</h2><button id="r-generate">Rewrite request from steps</button></div>
        <div id="routine-steps"></div>
        <button id="add-step">${icon('add')}Add step</button>
        <p>Use the input button on a step to replace its value throughout. Check any text that remains. Saving keeps the request and steps in this browser.</p>
        ${errorArea}<div class="end"><button class="secondary" id="r-cancel">Cancel</button><button class="primary" id="routine-save">Save routine</button></div>
      </section>`;
    $('#routine-name').oninput=e=>obj.name=e.target.value;
    $('#routine-request').oninput=e=>obj.request=e.target.value;
    $('#r-generate').onclick=()=>$('#routine-request').value=obj.request=describe(obj.steps);
    $('#routine-back').onclick=$('#r-cancel').onclick=gallery;
    function rows(){
      $('#routine-steps').innerHTML=obj.steps.map(([verb,value],i)=>`<div class="routine-step">
        <b>${i+1}</b><select aria-label="Action ${i+1}">${Object.entries(verbs).map(([v,text])=>`<option value="${v}" ${v===verb?'selected':''}>${text}</option>`).join('')}</select>
        <input aria-label="Value ${i+1}" value="${esc(value)}" maxlength="300">
        <div class="r-actions">
          <button title="Turn value into input" data-parameter>+ Input</button>
          <button title="Move step up" class="icon" data-move ${i?'':'disabled'}>${icon('up')}</button>
          <button title="Remove step" class="icon" data-remove ${obj.steps.length===1?'disabled':''}>${icon('x')}</button>
        </div></div>`).join('');
      $('#add-step').disabled=obj.steps.length>=10;
      view.querySelectorAll('.routine-step').forEach((row,i)=>{
        const value=row.querySelector('input');
        row.querySelector('select').onchange=e=>{
          obj.steps[i][0]=e.target.value;
          if(e.target.value==='close')value.value=obj.steps[i][1]='desktop';
        };
        value.oninput=e=>obj.steps[i][1]=e.target.value;
        row.querySelector('[data-remove]').onclick=()=>{obj.steps.splice(i,1);rows()};
        row.querySelector('[data-move]').onclick=()=>{obj.steps.splice(i-1,0,obj.steps.splice(i,1)[0]);rows()};
        row.querySelector('[data-parameter]').onclick=()=>{
          const literal=value.value.slice(value.selectionStart,value.selectionEnd)||value.value;
          parameter(literal);
        };
      });
    }
    rows();
    $('#add-step').onclick=()=>{obj.steps.push(['note','']);rows()};
    function parameter(literal){
      modal('Make an input',`<div class="r-fields"><label>Text to replace<input id="input-literal" value="${esc(literal)}" maxlength="300"></label>
        <label>Input name<input id="input-name" placeholder="project" maxlength="24"></label>
        <p>Use lowercase letters, digits and underscores. This replaces every matching piece of text in the request and steps.</p>
        <p id="param-error" role="alert"></p>
        <button class="primary" id="add-input">Replace matches</button></div>`);
      $('#input-name').focus();
      $('#add-input').onclick=()=>{
        const text=$('#input-literal').value;
        const name=$('#input-name').value.trim();
        if(!/^[a-z][a-z0-9_]{0,23}$/.test(name)||['constructor','prototype'].includes(name)){
          $('#param-error').textContent='Use a name like client or topic_2.';return;
        }
        if(!text.trim()||/[{}]/.test(text)||!obj.steps.some(([,v])=>v.includes(text))){
          $('#param-error').textContent='Choose some plain text from a step.';return;
        }
        const replace=s=>s.split(/({{[a-z][a-z0-9_]*}})/g).map((part,i)=>i%2?part:part.replaceAll(text,'{{'+name+'}}')).join('');
        $('#routine-request').value=obj.request=replace(obj.request);
        obj.steps=obj.steps.map(([verb,v])=>[verb,replace(v)]);
        rows();close();
      };
    }
    $('#routine-save').onclick=async e=>{
      const button=e.target;
      button.disabled=true;
      try{
        const {routine}=await inspect(obj);
        if(!active()||!button.isConnected)return;
        const saved=read();
        if(index===null)saved.unshift(routine);
        else{
          if(JSON.stringify(saved[index])!==JSON.stringify(draft))throw new Error('Your library changed. Reopen this routine to edit it.');
          saved[index]=routine;
        }
        localStorage.setItem(storage,JSON.stringify(saved));
        await detail(routine,index??0,null);
        toast('Saved in this browser.');
      }catch(err){displayError(err)}
      finally{button.disabled=false}
    };
  }

  async function detail(subject,index,starter){
    const {routine,fields}=await inspect(subject);
    if(!active())return;
    const examples=starter?.examples||[];
    view.innerHTML=`${back}
      <div class="title"><div><h1>${esc(routine.name)}</h1><p>${routine.steps.length} steps · Sandbox only</p></div>
      <div class="r-actions">
        <button class="secondary" id="routine-edit">${icon('compose')}${starter?'Edit a copy':'Edit'}</button>
        <button class="secondary" id="routine-export">${icon('down')}Export JSON</button>
        ${starter?'':'<button id="routine-delete">Delete</button>'}
      </div></div>
      <div class="routine-columns">
        <div class="card r-box r-fields">
          <div class="r-heading"><h2>Inputs</h2>
          ${starter?`<select id="r-example" aria-label="Example">${examples.map((v,i)=>`<option value="${i}">Example ${i+1}</option>`).join('')}</select>`:''}</div>
          ${fields.map(k=>`<label>${esc(k.replaceAll('_',' '))}<input autocomplete="off" data-field="${esc(k)}" maxlength="300" placeholder="Enter ${esc(k)}" value="${esc(examples[0]?.[k]||'')}"></label>`).join('')||'<p>This routine uses fixed values.</p>'}
          <button class="primary" id="routine-preview">${icon('eye')}Preview changes</button>
          ${errorArea}
          <p>Replay uses the saved steps. It runs locally without a model. Export includes the template and its fixed text. Input values stay out of the template.</p>
        </div>
        <div class="card r-box">
          <h2>Request</h2><p id="routine-prompt"></p>
          <h2>Replay</h2>
          <div id="routine-plan"></div>
        </div>
      </div>
      <div class="card r-box r-grade">
        <div class="r-heading"><h2>Can a model do this?</h2>
        <button class="secondary" id="routine-compare">${icon('chart')}Compare models</button></div>
        <p>Test this request in an empty sandbox. The model sees only the request. Every field must match the result of your routine.</p>
        <div id="routine-models" hidden></div><div id="routine-results"></div>
      </div>`;
    $('#routine-back').onclick=gallery;
    $('#routine-edit').onclick=()=>editor(routine,index);
    $('#routine-export').onclick=()=>download('open-dive-routine.json',routine);
    if(!starter)$('#routine-delete').onclick=()=>{
      modal('Delete routine?',`<p>Remove “${esc(routine.name)}” from this browser? Your sandbox stays as it is.</p>
        <div class="end"><button class="secondary" data-dismiss>Cancel</button><button class="primary" id="delete-confirm">Delete routine</button></div>`);
      $('#delete-confirm').onclick=()=>{
        close();
        try{
          const saved=read();
          if(JSON.stringify(saved[index])!==JSON.stringify(routine))throw new Error('Your library changed. Reopen this routine.');
          saved.splice(index,1);localStorage.setItem(storage,JSON.stringify(saved));gallery();
        }catch(err){displayError(err)}
      };
    };
    const pane=$('#routine-plan'), inputs=[...view.querySelectorAll('[data-field]')];
    const values=()=>Object.fromEntries(inputs.map(input=>[input.dataset.field,input.value]));
    let revision=0;
    function invalidate(){
      revision++;
      $('#routine-error').textContent='';
      $('#routine-models').hidden=true;
      $('#routine-compare').disabled=false;
      $('#routine-results').replaceChildren();
      const entries=values();
      const fill=text=>text.replace(/{{([a-z][a-z0-9_]*)}}/g,(all,key)=>entries[key]||all);
      $('#routine-prompt').textContent=fill(routine.request);
      pane.innerHTML=routine.steps.map(([verb,v])=>`<div class="r-line"><span class="r-icon ${types[verb]}">${icon(types[verb])}</span><b>${verbs[verb]}</b><span>${esc(fill(v))}</span></div>`).join('');
    }
    inputs.forEach(input=>input.oninput=invalidate);
    if(starter)$('#r-example').onchange=e=>{
      for(const input of inputs)input.value=examples[Number(e.target.value)][input.dataset.field];
      invalidate();
    };
    invalidate();
    $('#routine-preview').onclick=async()=>{
      const snapshot=host.state(),rev=revision;
      $('#routine-error').textContent='';
      try{
        const result=await api('routine/preview',{state:snapshot,routine,values:values()});
        if(!pane.isConnected||rev!==revision)return;
        showPlan(pane,snapshot,result.frames,frames=>host.replay(snapshot,frames,routine.name));
      }catch(err){if(pane.isConnected&&rev===revision)displayError(err)}
    };
    $('#routine-compare').onclick=()=>{
      const form=$('#routine-models');
      form.hidden=!form.hidden;
      if(!form.hidden)setupComparison(form,config,routine,values,()=>revision);
    };
  }
  if(recorded)editor({version:1,name:'',request:describe(recorded),steps:recorded});
  else gallery();
}
function showPlan(pane,before,frames,apply){
  function select(n){
    const after=frames[n-1].state;
    const changes=Object.keys(items).filter(k=>JSON.stringify(before[k])!==JSON.stringify(after[k]));
    pane.innerHTML=`<p>Choose how far to replay. Later steps stay out.</p>
      ${frames.map((f,i)=>`<button class="r-through" data-through="${i+1}" aria-pressed="${i<n}"><b>${i+1}</b>${esc(f.message)}</button>`).join('')}
      <details class="r-diff"><summary>${changes.length?'Changes to '+changes.map(k=>items[k].toLowerCase()).join(', '):'No changes'}</summary>
      ${changes.map(k=>`<div><b>${esc(items[k])}</b> <del>${rendered(before[k])||'Desktop'}</del> → <ins>${rendered(after[k])||'Desktop'}</ins></div>`).join('')}</details>
      <div class="r-actions"><button class="primary" id="routine-apply" ${changes.length?'':'disabled'}>${icon('play')}Apply ${n} step${n===1?'':'s'}</button><small>Undo restores the sandbox.</small></div>`;
    for(const btn of pane.querySelectorAll('[data-through]'))btn.onclick=()=>select(Number(btn.dataset.through));
    $('#routine-apply').onclick=()=>{
      try{apply(frames.slice(0,n))}catch(e){displayError(e)}
    };
  }
  select(frames.length);
}

function setupComparison(form,config,routine,values,current){
  const options=config.models;
  const box=$('#routine-results'), toggle=$('#routine-compare');
  form.innerHTML=`<div class="r-choices">${options.map(m=>`<label><input type="checkbox" value="${esc(m.id)}">${esc(m.name)}${m.id==='rules'?' (baseline)':''}</label>`).join('')}</div>
    <div class="r-actions"><button class="primary" id="routine-run" disabled>Run comparison</button><button id="r-all">Select all models</button><small id="r-progress" role="status"></small></div>`;
  const checkboxes=[...form.querySelectorAll('input')], run=$('#routine-run'), progress=$('#r-progress');
  $('#r-all').onclick=()=>{
    const real=checkboxes.filter(c=>c.value!=='rules');
    const selected=real.every(c=>c.checked);
    for(const c of real)c.checked=!selected;
    form.onchange();
  };
  if(!options.some(m=>m.id!=='rules'))$('#r-all').hidden=true;
  form.onchange=()=>run.disabled=!checkboxes.some(c=>c.checked);
  run.onclick=async()=>{
    const selected=checkboxes.filter(c=>c.checked).map(c=>options.find(m=>m.id===c.value));
    const rev=current(), data={routine:routine.name,created:new Date().toISOString(),results:[]};
    const valid=()=>rev===current()&&run.isConnected&&location.hash==='#routines';
    const params=values();
    let cancel=false;
    const start=run.onclick;
    run.onclick=()=>{cancel=true;run.disabled=true;progress.textContent='Finishing current model…'};
    run.textContent='Stop after model';toggle.disabled=true;
    for(const c of checkboxes)c.disabled=true;
    form.querySelector('#r-all').disabled=true;
    box.replaceChildren();
    try{
      for(const m of selected){
        if(!valid()||cancel)break;
        progress.textContent='Trying '+m.name+' · '+(data.results.length+1)+' of '+selected.length;
        const row=await api('routine/judge',{model:m.id,routine,values:params});
        if(!valid())return;
        data.results.push(row);
        const detail=document.createElement('details');
        detail.className='trial';
        detail.innerHTML=`<summary><strong>${logo(m.id)}${esc(m.name)}</strong>
          <b class="${row.passed?'r-pass':'r-fail'}">${row.passed?'Pass':'Fail'}</b>
          <span>${m.id==='rules'?'Rules':Math.round(row.ms)+' ms'}</span>${icon('down')}</summary>
          <small>${esc(row.request)}</small>
          ${row.error?`<p>${esc(row.error)}</p>`:''}
          ${Object.entries(row.differences).map(([key,d])=>`<p><b>${items[key]}</b> · Expected ${rendered(d.expected)||'Desktop'} · Got ${rendered(d.actual)||'Desktop'}</p>`).join('')}
          <pre>${esc(JSON.stringify(row.steps))}</pre>`;
        box.append(detail);
      }
      progress.textContent=String(data.results.length)+' of '+selected.length+' tested';
    }catch(err){if(valid())progress.textContent=err.message+' Check that the routine works in an empty sandbox.'}
    finally{
      if(valid()){
        if(data.results.length){
          box.insertAdjacentHTML('beforeend','<div class="r-actions"><button class="secondary" id="routine-report">Export results</button><small>Includes the filled request and model outputs.</small></div>');
          $('#routine-report').onclick=()=>download('routine-comparison.json',data);
        }
        for(const c of checkboxes)c.disabled=false;
        form.querySelector('#r-all').disabled=toggle.disabled=run.disabled=false;
        run.textContent='Run comparison';run.onclick=start;
      }
    }
  };
}
