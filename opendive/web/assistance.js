import {$,esc,toast} from './ui.js';

const storageKey='dive-assistance';
const defaults={pace:'balanced',detail:'full',color:'rose',ink:'white',background:'black',
  instructions:'',paired:false,early:true,remember:true,view:'full',left:0,right:0,top:0,bottom:0};
let preferences={...defaults};
try { preferences={...defaults,...JSON.parse(localStorage.getItem(storageKey)||'{}')}; } catch {}
const recent={sandbox:[],desktop:[]};
const colors=['rose','blue','green','yellow','white','black','purple','red'];

export function options(desktop) {
  const {early,remember,...settings}=preferences;
  const memory=remember?[...recent[desktop?'desktop':'sandbox']]:[];
  return {...settings,remember,memory};
}
export function remember(task,desktop){
  if(!preferences.remember)return;
  const history=recent[desktop?'desktop':'sandbox'];
  history.push(task);
  if(history.length>3)history.shift();
}
export function forget(){
  recent.sandbox.length=recent.desktop.length=0;
}
export function spokenApps(text){
  // Recognizers sometimes drop the plural ending of app names.
  return text.replace(/^(open|show|launch) (note|file|task)\b/i,'$1 $2s')
    .replace(/^((?:open|show|launch) (?:Notes|Files|Tasks|Calculator|Appearance))[,!.]?\s+and\s+(?=write|open|add|create|show|save|calculate)/i,'$1 then ');
}
export function firstClause(text){
  if(!preferences.early)return '';
  const parts=spokenApps(text.trim()).split(/\s+(?:and\s+)?then\s+|[,!.]\s+/i);
  const clause=parts[0].replace(/[,!.?]+$/,'').trim();
  if(!/^(?:open|show|launch) (?:Files|Tasks|Notes|Calculator|Appearance)$/i.test(clause))return '';
  return clause;
}
export function isStyle(task){
  return /^(?:(?:clear|remove|dismiss|hide)(?: the| all| my)? (?:drawings?|marks?|annotations?|pointer|overlay|screen notes?)|(?:change|make|set) (?:the )?(?:overlay )?(?:text|background|marker|pointer)(?: colou?r)? (?:to )?\w+)[.!?]*$/i.test(task);
}

function select(key,label,names){
  return `<label>${label}<select data-pref="${key}">${Object.entries(names).map(([id,text])=>`<option value="${id}" ${preferences[key]===id?'selected':''}>${text}</option>`).join('')}</select></label>`;
}
function check(key,label){
  return `<label class="opt"><input type="checkbox" data-pref="${key}" ${preferences[key]?'checked':''}>${label}</label>`;
}
export function settingsHTML(){
  const palette=Object.fromEntries(colors.map(color=>[color,color[0].toUpperCase()+color.slice(1)]));
  return `<div class="assist-settings">
  <h3>How you work</h3>
  <label for="preferences">Custom instructions</label>
  <textarea id="preferences" data-pref="instructions" maxlength="500" rows="3" placeholder="For example, use Notes for planning.">${esc(preferences.instructions)}</textarea>
  <p>Saved in this browser. Leave out passwords and private details. Benchmarks ignore these preferences.</p>
  ${check('remember','Remember my last three requests in this tab')}
  <button type="button" id="forget" class="text-link">Clear remembered requests</button>
  <h3>Desktop controls</h3>
  ${select('pace','Action speed',{deliberate:'Deliberate',balanced:'Balanced',fast:'Fast'})}
  ${select('detail','Screen detail',{full:'Full · 1400 px',fast:'Fast · 800 px'})}
  ${select('view','Model view',{full:'Full display',window:'Active window',trim:'Window with margins'})}
  <div id="r-privacy" hidden>
    <div id="r-mask"><span>Visible to model</span></div>
    <div class="r-margins">${['top','bottom','left','right'].map(k=>`<label>${k} %<input type="number" min="0" max="45" value="${Number(preferences[k])}" data-pref="${k}"></label>`).join('')}</div>
  </div>
  <p id="r-view-note" hidden>The panel captures the screen locally, then blacks out everything outside this rectangle before sending images to the model. Overlapping windows and alerts inside it remain visible. This setting does not restrict keyboard actions.</p>
  ${check('paired','Pair two windows in Review or Auto')}
  <p>Choose A and B in the native panel. Switching windows and dragging require review. A smaller image may miss fine details.</p>
  <h3>On-screen guidance</h3>
  ${select('color','Marker',palette)}${select('ink','Text',palette)}${select('background','Background',palette)}
  <div id="colorPreview">Locate the export button</div>
  ${check('early','Preview spoken app switches in the sandbox')}
  <p>Say “Open Notes, then …” to preview a first step while speaking. Real desktop inputs wait for a finished request. Press ⌘D or Ctrl+D to toggle live voice.</p>
  <p>Changes apply to the next task.</p></div>`;
}
export function bindSettings(clear){
  const preview=()=>{
    $('#r-privacy').hidden=preferences.view!=='trim';
    $('#r-view-note').hidden=preferences.view==='full';
    $('#r-mask span').style.inset=['top','right','bottom','left'].map(k=>Number(preferences[k])+'%').join(' ');
    const resolve=color=>color==='rose'?'#ff315c':color;
    Object.assign($('#colorPreview').style,{color:resolve(preferences.ink),backgroundColor:resolve(preferences.background),borderColor:resolve(preferences.color)});
  };
  preview();
  for(const field of document.querySelectorAll('[data-pref]')){
    field.oninput=()=>{
      const key=field.dataset.pref;
      let value=field.type==='checkbox'?field.checked:field.value.replace(/\s+/g,' ').trim();
      if(field.type==='number'){
        value=Math.min(45,Math.max(0,Math.round(Number(value))));
        if(field.value!=='')field.value=value;
      }
      if((key==='ink'&&value===preferences.background)||(key==='background'&&value===preferences.ink)){
        field.value=preferences[key];toast('Choose different text and background colors.');return;
      }
      preferences[key]=value;
      if(key==='remember'&&!value)clear();
      localStorage.setItem(storageKey,JSON.stringify(preferences));
      preview();
    };
  }
  $('#forget').onclick=clear;
}
