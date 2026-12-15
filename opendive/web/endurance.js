import {esc} from './ui.js';

export function rangeFor(suite, scope, size) {
  const ids=Array.from({length:size},(_,i)=>i);
  if(scope==='all')return ids;
  if(scope==='marathon')return ids.slice(suite==='projects'?-2:-4);
  if(scope==='short')return ids.slice(0,suite==='projects'?8:4);
  return [Number(scope)];
}

export function runOptions(labels, suite, scope, seed, active) {
  const longest=suite==='projects'?'Marathons · 32 and 48 requests':'Longest · 20 records';
  const choices=[['all','All cases'],['short','Shortest cases'],['marathon',longest],
    ...labels.map((label,i)=>[String(i),'#'+(i+1)+' · '+label])];
  const items=choices.map(([id,label])=>
    `<option value="${id}" ${scope===id?'selected':''}>${esc(label)}</option>`).join('');
  return `<div class="long-options">
    <label>Cases<select id="extent" ${active?'disabled':''}>${items}</select></label>
    <label>Seed<input id="seed" type="number" min="0" max="4294967295" required value="${seed}" ${active?'disabled':''}></label>
    <small>Seed 0 matches the reference. Change it for new test data.</small>
  </div>`;
}

export function checkpointText(row,i) {
  const c=row.checks?.[i];
  if(!c)return '';
  const diff=Object.entries(c.diff||{}).map(([key,d])=>
    `<code>${esc(key)} · Expected ${esc(JSON.stringify(d.expected))} · Got ${esc(JSON.stringify(d.actual))}</code>`).join('');
  return `<small class="checkpoint ${c.passed?'pass':'fail'}">${c.passed?'Correct':esc(c.error||c.failure)}</small>${diff}${c.reply?`<code>${esc(c.reply)}</code>`:''}`;
}

export function recordText(row) {
  if(row.suite!=='screen-runs')return '';
  return row.checks.map((check,i)=>`<small class="checkpoint ${check.passed?'pass':'fail'}">
    Record ${i+1} · Step ${check.step} · ${esc(check.actual.join(' / '))} · ${check.passed?'Correct':'Expected '+esc(check.expected.join(' / '))}
  </small>`).join('');
}

export function progressStats(rows) {
  return {
    correct:rows.reduce((v,r)=>v+r.correct,0),
    possible:rows.reduce((v,r)=>v+r.total,0),
    prefix:Math.max(...rows.map(r=>r.prefix))
  };
}

// The server evaluates the full case on the ordinary benchmark code path.
// Progress contains counts only. No grading feedback goes back to the model.
export async function runLongCase(body, signal, progress) {
  const response=await fetch('/api/evaluate',{
    method:'POST',signal,
    headers:{Accept:'application/x-ndjson','Content-Type':'application/json',
             'X-Open-Dive':document.querySelector('meta[name=token]').content},
    body:JSON.stringify(body)
  });
  if(!response.ok)throw Error('Could not start. Refresh the workspace and try again.');
  const reader=response.body.getReader();
  const decoder=new TextDecoder();
  let pending='';
  while(true){
    const {done,value}=await reader.read();
    if(done)throw Error('Connection lost during this case.');
    pending+=decoder.decode(value,{stream:true});
    const lines=pending.split('\n');
    pending=lines.pop();
    for(const line of lines){
      const event=JSON.parse(line);
      if(event.error)throw Error(event.error);
      if(event.result)return event.result;
      progress(event);
    }
  }
}
