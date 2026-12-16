'use strict';
const id = key => document.getElementById(key);
const {sets,limit}=JSON.parse(id('challenge-data').textContent);
const symbols={yes:'✓',no:'×',later:'–'};
let group, round, state, clicks, scores, passCount, modelCount, revision=0;
function add(parent,tag,label,cls=''){
  const element=document.createElement(tag);
  element.className=cls;
  element.textContent=label;
  parent.append(element);
  return element;
}
function start(){
  const number=Number(location.hash.slice(1));
  group=Number.isInteger(number)&&number>0&&number<=sets.length?number-1:0;
  id('set').value=group+1;
  scores=[];
  round=0;
  id('task').hidden=false;
  id('results').hidden=true;
  newTask();
}
function switchSet(n){
  history.replaceState(null,'','#'+n);
  start();
  id('prompt').focus({preventScroll:true});
  window.scrollTo(0,0);
}
function newTask(){
  const task=sets[group][round];
  state=clicks=0;
  id('round').textContent=`Task ${round+1} / 3    ·    ${task.kind}`;
  id('prompt').textContent=task.task;
  id('feedback').hidden=true;
  const form=id('form');
  form.hidden=false;
  form.replaceChildren();
  const makeButton=(host,label,key)=>{
    const b=add(host,'button',label);
    b.dataset.key=key;
    b.onclick=()=>play(key);
    return b;
  };
  for(const section of task.groups){
    const field=add(form,'fieldset','');
    add(field,'legend',section.heading);
    const row=add(field,'div','',section.heading==='Options'?'options':'buttons');
    for(const b of section.buttons){
      const item=makeButton(row,b.label,b.key);
      if(b.key.startsWith('option'))add(item,'span','');
    }
  }
  const actions=add(form,'div','','bottom');
  if(task.states[0].moves.cancel)makeButton(actions,'Cancel','cancel');
  else add(actions,'span','Practice task · No real changes');
  makeButton(actions,task.submit,'save').className='primary';
  updateControls();
  updateScore();
}
function updateControls(){
  const on=sets[group][round].states[state].on;
  for(const b of id('form').querySelectorAll('fieldset button')){
    const active=on.includes(b.dataset.key);
    b.setAttribute('aria-pressed',active);
    if(b.lastElementChild)b.lastElementChild.textContent=active?'On':'Off';
  }
  const left=limit-clicks;
  id('remaining').textContent=left+' action'+(left===1?'':'s')+' left';
}
function updateScore(){
  revision++;
  id('fallback').hidden=true;
  id('copy').textContent=scores.length===3?'Copy my score':'Copy challenge link';
  const board=id('scores');
  board.replaceChildren();
  const columns=add(board,'div','','column-names');
  add(columns,'span','Task');
  add(columns,'em','You');
  add(columns,'em','AI');
  passCount=scores.filter(Boolean).length;
  modelCount=sets[group].slice(0,scores.length).filter(t=>t.models[0].passed).length;
  id('total').textContent=passCount+'/3';
  id('opponent').textContent=modelCount+'/3';
  sets[group].forEach((t,i)=>{
    const result=add(board,'div','',i===scores.length?'current':'');
    add(result,'span',t.kind);
    for(const [name,done] of [['You',scores[i]],['Model',t.models[0].passed]]){
      const status=i>=scores.length?'later':done?'yes':'no';
      const mark=add(result,'b',symbols[status],status);
      mark.setAttribute('aria-label',name+' '+({yes:'passed',no:'missed',later:'pending'})[status]);
    }
  });
}
function play(key){
  if(scores.length!==round)return;
  const task=sets[group][round];
  const change=task.states[state].moves[key];
  clicks++;
  if(typeof change==='number'){
    state=change;
    updateControls();
    if(clicks<limit)return;
  }
  const passed=!!change.passed;
  scores.push(passed);
  updateScore();
  id('form').hidden=true;
  id('remaining').textContent=clicks+' action'+(clicks===1?'':'s')+' used';
  const box=id('feedback'),model=task.models[0];
  box.replaceChildren();
  box.hidden=false;
  const yours=add(box,'div','','note '+(passed?'yes':'no'));
  add(yours,'strong',passed?'Correct · +1 point':'Missed');
  add(yours,'p',passed?'You finished in '+clicks+' actions.':change.error||'You reached the six-action limit before submitting.');
  const theirs=add(box,'div','','note');
  add(theirs,'strong','Qwen3-VL 8B '+(model.passed?'got it right':'missed it'));
  add(theirs,'p',model.steps.join(' → ')||model.failure);
  if(!model.passed&&model.error)add(theirs,'p',model.error);
  const links=add(box,'div','','bottom');
  add(links,'a','Replay the model ↗').href=model.link;
  links.querySelector('a').target='_blank';
  links.querySelector('a').rel='noopener';
  const next=add(links,'button',round===2?'See results →':'Next task →','primary');
  next.id='next';
  next.onclick=()=>{
    round++;
    if(round===3)finish();else newTask();
    id(round===3?'verdict':'prompt').focus({preventScroll:true});
    if(innerWidth<760)window.scrollTo(0,0);
  };
  next.focus({preventScroll:true});
}
function finish(){
  id('copy-score').textContent='Copy score';
  id('task').hidden=true;
  id('results').hidden=false;
  id('verdict').textContent=passCount>modelCount?'You beat the 8B model.':passCount===modelCount?'It’s a tie.':'Qwen3-VL 8B wins this set.';
  id('scoreline').textContent=`You scored ${passCount}/3. Qwen3-VL 8B scored ${modelCount}/3.`;
  const tasks=sets[group];
  id('review').replaceChildren();
  for(const t of tasks){
    const link=add(id('review'),'a',t.kind,'replay');
    link.href=t.models[0].link;
    add(link,'span',t.models[0].passed?'Passed ↗':'Missed ↗');
  }
  const models=tasks[0].models.map((m,i)=>({name:m.name,tally:tasks.filter(t=>t.models[i].passed).length}));
  const list=id('standings');
  list.replaceChildren();
  for(const row of [{name:'You',tally:passCount},...models].sort((a,b)=>b.tally-a.tally)){
    const line=add(list,'li',row.name,row.name==='You'?'player':'');
    add(line,'b',row.tally+'/3');
  }
}
async function copy(button){
  const token=revision;
  const url=document.querySelector('link[rel=canonical]').href+'#'+(group+1);
  const message=(scores.length===3?`I scored ${passCount}/3 on Open Dive. Qwen3-VL 8B got ${modelCount}/3. Try the same tasks. `:'')+url;
  try{
    await navigator.clipboard.writeText(message);
    if(token===revision)button.textContent='Copied ✓';
  }catch{
    if(token===revision){
      const field=id('fallback');
      field.value=message;
      field.hidden=false;
      field.select();
    }
  }
}
for(const key of ['copy','copy-score'])id(key).onclick=()=>copy(id(key));
id('set').onchange=e=>switchSet(Number(e.target.value));
id('another').onclick=()=>switchSet((group+1)%sets.length+1);
id('retry').onclick=()=>switchSet(group+1);
window.addEventListener('hashchange',start);
start();
