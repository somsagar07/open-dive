import {$,api,appIcon,apps,close,download,esc,icon,logo,modal,toast} from './ui.js';
import {landscape} from './scene.js';
import {benchmarks} from './benchmarks.js';
import {voice,liveVoice} from './voice.js';
import {macSetup} from './mac.js';
import {routines} from './routines.js';
import {bindSettings,firstClause,forget,isStyle,options,remember,settingsHTML,spokenApps,seenApp} from './assistance.js';
import {setupPanel} from './setup.js';

let cfg, state, model, computer=false, run=null, log=[], stack=[], count=0, latency=0;
let teaching=null, recorded=null;
const wait = ms => new Promise(resolve=>setTimeout(resolve, ms));
const getModel = id=>cfg.models.find(m=>m.id===id);
const last = id=>localStorage.getItem('dive-'+id);
const save = (id,value)=>localStorage.setItem('dive-'+id,value);
const speed = ()=>Number(last('speed')||700);
const currentModels = ()=>cfg.models.filter(m=>!computer||m.vision);
const selected = ()=>currentModels().find(m=>m.id===last(computer?'vision':'model')) ||
 (computer&&getModel('Qwen/Qwen3-VL-8B-Instruct')) || currentModels()[0];
const recording = voice(text=>{ $('#prompt').value=text; $('#prompt').focus() });
let previewState=null;
function endPreview(){
 if(!previewState)return;
 state=previewState;previewState=null;$('#early').hidden=true;drawWindow();
}
function previewSpeech(text){
 if(computer||run||!state)return;
 const clause=firstClause(text);
 if(!clause)return endPreview();
 const app=Object.keys(apps).find(k=>clause.toLowerCase().endsWith(' '+k.toLowerCase()));
 if(!app)return;
 if(!previewState)previewState=state;
 state={...previewState,app};drawWindow();$('#early').hidden=false;
}
function panelControl(command,task){
 return api('control',{command,task}).catch(e=>toast(e.message));
}
const live=liveVoice(()=>{
 endPreview();
 if(run&&!run.paused&&(!computer||!['ask','guide'].includes(controlMode())))setPaused(true);
},text=>{
 endPreview();
 const command=text.toLowerCase().replace(/[.!?,]/g,'').trim();
 if(command==='stop listening'){live.stop();return}
 if(['stop','cancel','stop task'].includes(command)){stop();return}
 if(['pause','hold on','pause task'].includes(command)){setPaused(true);return}
 if(['resume','continue','resume task'].includes(command)){setPaused(false);return}
 dispatchTask(computer?text:spokenApps(text));
},previewSpeech,endPreview);
const controlMode=()=>$('#controlMode input:checked').value;
$('#controlMode').onchange=()=>{
 $('#modeHelp').textContent={
   review:'Start in the desktop panel and switch to your app. Review a screenshot before each action.',
   guide:'Follow the on-screen markers yourself. Press F7 after each step. Open Dive won’t click or type.',
   ask:'Ask about the screen or say “Circle the Save button”. Start with “Watch” to compare a change. F7 compares again. F6 opens Review.',
   auto:'Experimental. Allow up to 10 inputs. Dragging, window switches and flagged actions require review. Move the mouse or type to take over.'
 }[controlMode()];
 suggestions();
};
$('#annotationTools').onclick=e=>{
 const cmd=e.target.closest('button')?.dataset.command;
 if(cmd&&run&&computer)panelControl(cmd);
};
window.addEventListener('pagehide',()=>{
 live.stop();
 recording.cancel();
 if(run&&computer)api('stop',{},true).catch(()=>{});
});
document.querySelectorAll('i[data-icon]').forEach(i=>i.innerHTML=icon(i.dataset.icon));
landscape($('#scene'));
function clock(){
 $('#time').textContent=new Date().toLocaleString('en-US',{weekday:'short',hour:'numeric',minute:'2-digit'});
}
clock(); setInterval(clock,10000);
$('#dock').innerHTML=Object.keys(apps).map(name=>`<button title="${name}" aria-label="${name}" data-app="${name}">${appIcon(name)}</button>`).join('');
$('#dock').onclick=e=>{
 const el=e.target.closest('[data-app]');
 if(el)manual([state.app===el.dataset.app?'close':'open',el.dataset.app]);
};
function drawWindow() {
 $('#scene').dataset.wall=state.wallpaper;
 const app=state.app, win=$('#window');
 $('#app-title').textContent=app||'Desktop';
 for(const btn of $('#dock').children)btn.classList.toggle('active',btn.dataset.app===app);
 win.hidden=!app;
 if(!app) return;
 let html='';
 if(['Files','Notes','Tasks'].includes(app)){
   const [verb,items,label]={Files:['folder',state.folders,'New folder'],Notes:['note',state.notes,'Write a note'],Tasks:['task',state.tasks,'New task']}[app];
   html=`<form id="manual"><input maxlength="300" required aria-label="${label}" placeholder="${label}"><button class="primary" title="Add">${icon('add')}</button></form><div class="items">`;
   if(!items.length) html+=`<div class="empty">${icon(apps[app])}<p>${{Files:'No folders yet',Notes:'No notes yet',Tasks:'No tasks yet'}[app]}</p></div>`;
   for(let i=items.length-1;i>=0;i--){
     const item=items[i];
     html+=app==='Tasks'?`<label><input type="checkbox" ${item.done?'checked':''} data-index="${i}"><span>${esc(item.text)}</span></label>`:`<div>${icon(apps[app])}${esc(item)}</div>`;
   }
   html+='</div>';
   win.dataset.verb=verb;
 } else if(app==='Appearance'){
   html='<h3>Desktop wallpaper</h3><div class="wallpapers">'+['Sunset','Twilight','Dawn'].map(v=>`<button data-wall="${v}">${v}${v===state.wallpaper?icon('check'):''}</button>`).join('')+'</div>';
 } else {
   html=`<form id="manual"><input required maxlength="70" placeholder="Expression" aria-label="Expression" value="${esc(state.expression)}"><button class="primary">=</button></form><div class="answer">${esc(state.result||'0')}</div><div class="keypad">${[...'789/456*123-0.()+', 'C','←','='].map(k=>`<button data-key="${k}">${k}</button>`).join('')}</div>`;
   win.dataset.verb='calculate';
 }
 win.innerHTML=`<div class="winbar"><span>${icon(apps[app])} ${app}</span><button class="icon" title="Close window" data-close>${icon('x')}</button></div><div class="winbody">${html}</div>`;
}
$('#window').addEventListener('click',e=>{
 const btn=e.target.closest('button');
 if(!btn) return;
 if(btn.hasAttribute('data-close'))manual(['close','desktop']);
 if(btn.dataset.wall)manual(['wallpaper',btn.dataset.wall]);
 if(btn.dataset.key){
    const k=btn.dataset.key, field=$('#manual input');
    if(k==='=') $('#manual').requestSubmit();
    else field.value=k==='C'?'':k==='←'?field.value.slice(0,-1):field.value+k;
 }
});
$('#window').onchange=e=>{
 if(e.target.dataset.index!==undefined){
    manual([e.target.checked?'complete':'reopen',state.tasks[e.target.dataset.index].text]);
 }
};
$('#window').onsubmit=e=>{
 e.preventDefault();
 manual([$('#window').dataset.verb,$('#manual input').value]);
};
function record(text) {
 log.push({time:new Date().toLocaleTimeString(),text});
}
function status(){
 $('#count').textContent=count+' action'+(count===1?'':'s');
 $('#latency').textContent=(latency/1000).toFixed(2)+' s';
 $('#undo').hidden=!stack.length||computer||!!run||teaching?.length===0;
 $('#undo').title=stack.at(-1)?.routine?'Undo entire routine':'Undo last change';
 $('#teach').hidden=computer;
 $('#teach').classList.toggle('recording',!!teaching);
 $('#teach').textContent=teaching?(teaching.length?'Finish · '+teaching.length:'Cancel'):'Teach';
 $('#teach').title=teaching?'Finish recording sandbox actions':'Record a sandbox routine';
 $('#status').textContent=run?(run.paused?'Paused':'Running'):'Ready';
 $('#status').previousElementSibling.classList.toggle('active',!!run);
}
function checkpoint(meta){
 stack.push({state,...meta});if(stack.length>60)stack.shift();
}
function apply(frame){
 const captured=!!teaching&&frame.action[0]!=='answer'&&teaching.length<10;
 checkpoint({captured});
 if(captured)teaching.push(frame.action);
 if(captured&&teaching.length===10)toast('Recorded 10 steps. Finish to edit this routine. Further steps are skipped.');
 state=frame.state;count++;record(frame.message);drawWindow();status();
}
async function manual(action){
 endPreview();
 if(run)stop();
 const before=state;
 try{
   const frame=await api('step',{state,action});
   if(before===state&&!computer&&!run)apply(frame);
 }catch(e){toast(e.message);drawWindow()}
}
$('#undo').onclick=()=>{
 if(!stack.length||computer||run)return;
 endPreview();
 const saved=stack.pop();
 state=saved.state;
 if(teaching&&saved.captured)teaching.pop();
 const text=saved.routine?'Undid routine · '+saved.routine:'Undid previous action';
 if(saved.routine)message(text,'muted');
 record(text);drawWindow();status();
};
function startTeaching(){
 if(run||recording.active())return toast('Finish the current task or dictation first.');
 live.stop();endPreview();
 if(computer)mode(false);
 teaching=[];status();location.hash='workspace';
 toast('Recording up to 10 sandbox steps. Use the apps or send a command, then choose Finish.');
}
$('#teach').onclick=()=>{
 if(!teaching)return startTeaching();
 if(run)return toast('Pause and stop the task before finishing the recording.');
 if(teaching.length)recorded=teaching;
 teaching=null;status();
 if(recorded)location.hash='routines';
 else toast('Recording cancelled.');
};
function replay(before,frames,name){
 if(run||teaching||recording.active()||state!==before)throw new Error('The workspace changed. Stop any active task and preview again.');
 if(computer)mode(false);
 checkpoint({routine:name});
 state=frames.at(-1).state;
 count+=frames.length;
 const summary=name+' · '+frames.length+' steps applied. Undo restores the whole sandbox.';
 for(const f of frames)record(f.message);
 message(summary);drawWindow();status();location.hash='workspace';
}
$('#log').onclick=()=>{
 modal('Activity log',log.length?`<div class="events">${log.map(row=>`<div><small>${esc(row.time)}</small><span>${esc(row.text)}</span></div>`).join('')}</div><button id="download" class="secondary">${icon('download')}Export JSON</button>`:'<p>Run a task or use the sandbox apps to see activity here.</p>');
 if($('#download'))$('#download').onclick=()=>download('open-dive-activity.json',log);
};
function reset(){
 live.stop();
 teaching=recorded=null;
 forget();
 if(run)stop();
 state=structuredClone(cfg.state);stack=[];log=[];latency=count=0;
 $('#prompt').value='';$('#messages').replaceChildren();$('#welcome').hidden=false;
 drawWindow();status();suggestions();
}
function confirmReset(){
 if(!log.length&&!run)return reset();
 modal('Start a new session?',`<p>This clears the chat, sandbox and session log. Your computer’s files are unaffected.</p><div class="end"><button class="secondary" data-dismiss>Cancel</button><button class="primary" id="confirm">Start new session</button></div>`);
 $('#confirm').onclick=()=>{close();reset()};
}
$('#new').onclick=$('#reset').onclick=confirmReset;
$('#expand').onclick=async()=>{
 if(document.fullscreenElement)await document.exitFullscreen();
 else await $('.monitor').requestFullscreen().catch(()=>toast('Fullscreen is unavailable in this browser.'));
};
function message(text,kind='assistant'){
 $('#welcome').hidden=true;
 const item=document.createElement('div');
 item.className='bubble '+kind;item.textContent=text;
 $('#messages').appendChild(item);$('#thread').scrollTop=$('#thread').scrollHeight;
 return item;
}
function busy(){
 $('#annotationTools').hidden=!(computer&&run&&['guide','ask'].includes(controlMode()));
 $('[data-command=refresh]').hidden=controlMode()!=='ask';
 $('#prompt').placeholder=run?'Send a new task to redirect…':'Describe a task…';
 $('#hint').textContent=run&&$('#prompt').value?'Enter to redirect':'Voice input';
 $('#submit').title=run?'Stop task':'Run task';
 $('#submit').innerHTML=icon(run?'stop':'up');
 $('#submit').classList.toggle('stop',!!run);
 $('#model').disabled=!!run;
 $('#pause').hidden=!run;
 $('#controlMode').disabled=!!run;
 $('#pause').title=run?.paused?'Resume':'Pause';
 $('#pause').innerHTML=icon(run?.paused?'play':'pause');
 status();
}
function finish(){
 const restore=run?.restoreMode;
 run=null;$('#pointer').hidden=true;
 if(restore){
   $('#controlMode [value='+restore+']').checked=true;
   $('#controlMode').onchange();
 }
 busy();
}
function stop(){
 if(!run)return;
 if(computer)api('stop').catch(e=>toast(e.message));
 run.pending?.remove();finish();
 message('Stopped.','muted');record('Stopped by user');
}
async function setPaused(paused){
 const token=run;
 if(!token||token.paused===paused)return;
 token.paused=paused;busy();
 if(computer){
   try{await api('control',{command:paused?'pause':'resume'})}
   catch(e){if(run===token){token.paused=!paused;busy();toast(e.message)}}
 }
}
$('#pause').onclick=()=>setPaused(!run?.paused);
document.addEventListener('keydown',event=>{
 if((event.metaKey||event.ctrlKey)&&event.key.toLowerCase()==='d'&&!event.repeat&&!$('#workspace').hidden){
   event.preventDefault();
   if(!$('#modal').open)$('#live').click();
 }
 if(event.key==='Escape'&&!$('#modal').open){live.stop();recording.cancel();stop()}
});
window.addEventListener('open-dive-hide',()=>{live.stop();recording.cancel();stop()});
window.addEventListener('open-dive-focus',()=>$('#prompt').focus());
async function session(task){
 const token=run={paused:false};
 message(task,'user');record(model.name+' · '+task);
 token.pending=message(computer?'Opening desktop panel…':'Planning with '+model.name+'…','pending');
 busy();
 try{
   if(computer){
      await api('desktop',{model:model.id,task,mode:controlMode(),options:options(true)});
      remember(task,true);
      token.started=true;
      const initialMs=latency;
      if(run!==token){await api('stop');return}
      token.pending.textContent='Follow the desktop panel. Press Esc to stop.';
      let offset=0;
      while(run===token){
        const reply=await api('status');
        if(run!==token)return;
        seenApp(reply.appKey);
        if(reply.mode==='review'&&['ask','guide'].includes(controlMode())){
           token.restoreMode=controlMode();
           $('#controlMode [value=review]').checked=true;
           $('#controlMode').onchange();
        }
        for(const text of reply.events.slice(offset)){
           record(text);message(text);
           if(/^(Click at|Type |Key |Scroll )/.test(text))count++;
        }
        offset=reply.events.length;latency=initialMs+(reply.ms||0);
        token.paused=reply.paused;busy();
        if(reply.done){message('Session ended.','muted');break}
        await wait(500);
      }
   }else{
     const data=await api('plan',{model:model.id,task,state,options:options(false)});
     if(run!==token)return;
     remember(task,false);
     latency+=data.ms;
     token.pending.remove();
     for(const frame of data.frames){
        const el=$('[data-app="'+(frame.state.app||'Appearance')+'"]');
        const rect=el.getBoundingClientRect(), parent=$('#screen').getBoundingClientRect();
        const ptr=$('#pointer');
        ptr.hidden=frame.action[0]==='answer';
        ptr.style.left=(rect.left-parent.left+rect.width*.6)+'px';ptr.style.top=(rect.top-parent.top+rect.height*.58)+'px';
        await wait(speed());
        while(token.paused&&run===token)await wait(100);
        if(run!==token)return;
        apply(frame);message(frame.message);
     }
     message(model.name+'  ·  '+(data.ms/1000).toFixed(2)+' s','muted');
   }
 }catch(e){
   if(run===token){record(e.message);message(e.message,'error');if(computer&&token.started)api('stop').catch(()=>{})}
 }finally{
   if(run===token){token.pending.remove();finish()}
 }
}
function submit(){
 if(recording.active())return;
 const task=$('#prompt').value.replace(/\s*\n\s*/g,' ').trim();
 if(!task)return $('#prompt').focus();
 $('#prompt').value='';dispatchTask(task);
}
function dispatchTask(task){
 endPreview();
 if(run&&computer){
    const command=task.toLowerCase().trim().replace(/[.!?]+$/,'');
    if(isStyle(task)){panelControl('style',task);return}
    if(['compare again','refresh screen'].includes(command)){panelControl('refresh');return}
    if(['do it for me','do it for me now','take over','switch to review'].includes(command)){
       panelControl('review');return;
    }
    api('control',{command:'redirect',task}).then(()=>{remember(task,true);message(task,'user');record(task)}).catch(e=>toast(e.message));
    return;
 }
 if(run)stop();
 session(task);
}
$('#composer').onsubmit=e=>{e.preventDefault();if(run)stop();else submit()};
$('#prompt').onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();submit()}};
$('#prompt').oninput=()=>{
 if(run&&$('#prompt').value)$('#hint').textContent='Enter to redirect';
 else $('#hint').textContent='Voice input';
};
function suggestions(){
 const options=computer&&controlMode()==='ask'?[
  ['note','Explain this screen','What is visible in this window?'],
  ['task','Point out a control','Circle the Save button and explain what it does.'],
  ['screen','Watch for changes','Watch this screen and explain what changed.']
 ]:computer?[
  ['note','Type a short greeting','Type Hello from Open Dive in the focused text field'],
  ['task','Move to the next field','Press Tab once to move to the next field'],
  ['screen','Scroll down the page','Scroll down one step']
 ]:[
  ['folder','Create a project folder','Create a folder named Projects'],
  ['note','Write a quick note','Write a note saying "Plan the weekend trip"'],
  ['sun','Change the wallpaper','Set the wallpaper to Twilight']
 ];
 $('#suggestions').innerHTML=options.map(([ico,label,task])=>`<button data-example="${esc(task)}"><span class="tile ${ico}">${icon(ico)}</span><span class="long">${label}</span><span class="short">${({folder:"Folder",note:"Note",sun:"Theme",task:"Tab",screen:"Scroll"})[ico]}</span>${icon('arrow')}</button>`).join('');
 $('#suggestions').onclick=e=>{
    const btn=e.target.closest('[data-example]');
    if(btn){$('#prompt').value=btn.dataset.example;$('#prompt').focus()}
 };
}
function selectModel(m){
 model=m;save(computer?'vision':'model',m.id);
 $('#model').innerHTML=logo(m.id)+'<span>'+esc(m.name)+'</span>'+icon('down');
 $('#model').title='Select model · '+m.provider;
}
function modelOptions(items){
 return items.map(m=>`<button class="option" data-select="${esc(m.id)}">${logo(m.id)}<span>${esc(m.name)}<small>${m.provider} · ${m.vision?'Vision + text':m.id==='rules'?'Pattern matching':'Text'}</small></span>${m.id===model.id?icon('check'):''}</button>`).join('');
}
$('#model').onclick=()=>{
 modal('Choose a model',modelOptions(currentModels())+'<a class="text-link" href="#models" data-dismiss>Manage local models →</a>');
 $('#modalContent').onclick=e=>{
   const btn=e.target.closest('[data-select]');
   if(btn){selectModel(getModel(btn.dataset.select));close()}
 };
};
function setupMac(){
 if(run)return toast('Stop your current task before changing Mac setup.');
 live.stop();
 return macSetup(cfg,async()=>{await connect(true);return cfg});
}
function mode(next){
 if(next===computer)return;
 if(teaching)return toast('Finish the sandbox recording before switching desktops.');
 if(next&&(!cfg.native||!cfg.models.some(m=>m.vision))){
   if(cfg.macOS&&cfg.native)return setupMac();
   modal('Desktop setup',`<p>Computer control needs Linux X11, Windows or macOS, Tk, Pillow, pynput and a local vision model. See the README for setup.</p><a class="text-link" data-dismiss href="#models">View models →</a>`);return;
 }
 if(run)stop();
 live.stop();
 computer=next;
 $('#mode span').textContent=next?'My computer':'Sandbox desktop';
 $('#desktop').hidden=next;$('#native').hidden=!next;$('#reset').hidden=next;
 $('#screen').classList.toggle('native',next);
 selectModel(selected());suggestions();status();
 if(log.length){const text=next?'Switched to my computer.':'Back in the sandbox.';record(text);message(text,'muted')}
}
$('#mode').onclick=()=>{
 modal('Choose a desktop',`<button class="option" id="sandboxMode">${icon('box')}<span>Sandbox desktop<small>Practice in five isolated apps.</small></span>${computer?'':icon('check')}</button><button class="option" id="hostMode">${icon('screen')}<span>My computer<small>Ask about the screen, follow a guide or review real inputs.</small></span>${computer?icon('check'):''}</button>`);
 $('#sandboxMode').onclick=()=>{close();mode(false)};
 $('#hostMode').onclick=()=>{close();mode(true)};
};
$('#settings').onclick=()=>{
 modal('Settings',`<label class="option">Sandbox action delay<select id="speed">${[200,700,1600].map(n=>`<option value="${n}" ${speed()===n?'selected':''}>${n} ms</option>`).join('')}</select></label>
 ${settingsHTML()}
 <h3>Voice input</h3><p>${cfg.speech?'Whisper Tiny English is installed. The mic button records up to 30 seconds for review. Live voice sends each phrase after a short silence. Say pause, resume, stop or stop listening.':'Install Whisper Tiny English from your project directory.'}</p>
 ${cfg.speech?'':'<code>hf download openai/whisper-tiny.en --include "*.json" --include "merges.txt" --include "model.safetensors" --local-dir .models/whisper-tiny.en</code>'}
 <h3>Session data</h3><p>Chat, screens and sandbox items stay in memory during a session. Model preferences and the latest run for each benchmark suite are saved in this browser.</p>
 <h3>Controls</h3><p>Enter sends a task. Escape stops the current task. You can also use a sandbox app manually to take over.</p>`);
 $('#speed').onchange=e=>save('speed',e.target.value);
 bindSettings(()=>{
    forget();
    if(run&&computer)panelControl('forget');
    toast('Remembered requests cleared. Your activity log is unchanged.');
 });
 if(cfg.macOS){
   const b=document.createElement('button');
   b.className='option';b.id='mac-setup';
   b.innerHTML=icon('screen')+'<span>Mac setup<small>Desktop permissions and local vision models</small></span>'+icon('right');
   b.onclick=()=>{close();setupMac()};
   $('#modalContent .body').prepend(b);
 }
};
function modelsPage(){
 $('#models').innerHTML=`<div class="title"><div><h1>Models</h1><p>Choose a local model for your next task.</p></div><button id="scan" class="secondary">${icon('refresh')}Refresh</button></div>
 <div class="card listing">${cfg.models.map(m=>`<div class="model-row">${logo(m.id)}<div><h3>${esc(m.name)}</h3><small>${esc(m.id==='rules'?'Simple sandbox commands without AI':m.id)}</small></div><span>${m.provider}</span><span class="badge">${m.vision?'Vision + text':m.id==='rules'?'Rules':'Text'}</span><button class="${m===model?'secondary':'primary'}" data-pick="${esc(m.id)}" ${m===model?'disabled':''}>${m===model?'Selected':'Use model'}</button></div>`).join('')}</div>
 <div class="card setup"><h2>Add another model</h2><p>Open Dive detects local Ollama models and supported Hugging Face checkpoints. Run a command in your terminal, then refresh.</p><code>ollama pull qwen3-vl:4b</code><code>hf download Qwen/Qwen3-1.7B</code><p>Vision models work with the sandbox and your computer. Text models use structured sandbox state. Quick commands supports simple instructions like “Open Files”.</p></div>`;
 $('#scan').onclick=()=>connect(true);
 if(cfg.macOS){
   const setup=$('#models .setup');
   if(cfg.packaged)setup.innerHTML='<h2>Add a local model</h2><p>Open Dive for Mac connects to Ollama on this computer. Use Mac setup to install a vision model, then choose it above.</p>';
   const b=document.createElement('button');
   b.className='secondary';b.textContent='Mac setup';b.onclick=setupMac;
   setup.append(b);
 }
 setupPanel(cfg,model,()=>!!run);
 $('#models').onclick=e=>{
   const id=e.target.closest('[data-pick]')?.dataset.pick;
   if(id){
     if(run)return toast('Stop the current session to switch models.');
     const m=getModel(id);if(!m.vision)mode(false);else save('vision',m.id);selectModel(m);location.hash='workspace';
   }
 };
}
function route(){
 if(!cfg)return;
 const quick=location.hash==='#quick';
 document.body.classList.toggle('quick',quick);
 if(quick&&!computer&&cfg.native&&cfg.models.some(m=>m.vision))mode(true);
 if(quick)$('#prompt').focus();
 const mac=cfg.macOS&&location.hash==='#mac-setup';
 if(mac)history.replaceState(null,'','#workspace');
 const page=['models','benchmarks','routines'].includes(location.hash.slice(1))?location.hash.slice(1):'workspace';
 if(page!=='workspace')live.stop();
 for(const el of document.querySelectorAll('main>section'))el.hidden=el.id!==page;
 for(const link of document.querySelectorAll('nav a'))link.classList.toggle('active',link.hash==='#'+page);
 document.title='Open Dive · '+page[0].toUpperCase()+page.slice(1);
 if(page==='models')modelsPage();
 if(page==='benchmarks')benchmarks(cfg,model);
 if(page==='routines'){
   if(teaching){
     if(run){location.hash='workspace';return toast('Stop the task before finishing this recording.')}
     if(teaching.length)recorded=teaching;
     teaching=null;status();
   }
   routines(cfg,{startTeaching,state:()=>state,replay},recorded);
   recorded=null;
 }
 if(mac)setupMac();
}
window.onhashchange=route;
let voiceConsent=false;
async function connect(refresh=false){
 try{
   cfg=await api('config');
   if(!refresh)reset();
   if(!currentModels().length)mode(false);
   selectModel(selected());
   $('#connection').textContent='Local server';$('.connection').classList.add('available');
   $('#live').onclick=()=>{
     if(!cfg.speech)return $('#settings').click();
     if(recording.active())return toast('Finish dictation first.');
     if(live.active())return live.stop();
     if(voiceConsent)return live.start();
     modal('Live voice','<p>Listen continuously and send each spoken task after a short pause. Nearby voices can trigger tasks. Audio is processed locally.</p><p>Say “pause”, “resume”, “stop” or “stop listening”. Use End live to turn the microphone off.</p><button class="primary" id="listen">Start listening</button>');
     $('#listen').onclick=()=>{voiceConsent=true;close();live.start()};
   };
   $('#mic').onclick=()=>cfg.speech?recording.toggle():$('#settings').click();
   route();
   if(refresh)toast('Local models refreshed.');
 }catch(e){
   $('#connection').textContent='Disconnected';$('.connection').classList.remove('available');
   toast(e.message+' · Run ./run.sh and reload.');
 }
}
connect();
