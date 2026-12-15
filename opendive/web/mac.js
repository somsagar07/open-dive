import {$,api,close,esc,icon,modal,toast} from './ui.js';

const grants=[
 ['screen','Screen Recording','Read the primary display during a task.'],
 ['input','Input Monitoring','Detect Esc, F7, F8 and manual takeover.'],
 ['accessibility','Accessibility','Send approved input in Review or Auto.']
];

export async function macSetup(config,refresh){
 modal('Mac setup','<p id="mac-check">Checking local services…</p>');
 const marker=$('#mac-check');
 const here=()=>marker.isConnected&&$('#modal').open;
 try{
   const status=await api('mac');
   if(!here())return;
   const ready=config.models.filter(m=>m.vision);
   const granted=status.permissions;
   const guide=ready.length&&granted.screen&&granted.input;
   const review=guide&&granted.accessibility;
   const rows=grants.map(([id,title,help])=>`
     <div class="mac-grant"><div><strong>${title}</strong><small>${help}</small></div>
      ${granted[id]?`<span>${icon('check')}Allowed</span>`:`<button class="secondary" data-grant="${id}">Set up</button>`}
     </div>`).join('');
   marker.outerHTML=`<div id="mac-body">
     <div class="mac-banner">${icon('screen')}<div><strong>${review?'Desktop ready':guide?'Guide ready':'Connect your desktop'}</strong>
     <small>${config.packaged?'Open Dive for Mac · Offline voice included':'Open Dive for Mac · Source edition'}</small></div></div>
     <h3>Vision model</h3>
     ${ready.length?`<p>${ready.length} available · <a href="#models" data-dismiss>Choose a model</a></p>`:''}
     ${status.ollama?`<div class="mac-download">
         <select id="mac-model" aria-label="Model to download">
           <option value="qwen3-vl:2b">Qwen3 VL 2B · 1.9 GB</option>
           <option value="qwen3-vl:4b">Qwen3 VL 4B · 3.3 GB</option>
           <option value="qwen3-vl:8b">Qwen3 VL 8B · 6.2 GB</option>
         </select><button id="mac-pull" class="secondary">Download</button></div>
         <small id="mac-progress" role="status">Ollama is running. Downloads are stored on this Mac.</small>`:
        `<p>${ready.length?'For more models, install':'Install'} and open <a href="https://ollama.com/download/mac" target="_blank" rel="noopener noreferrer">Ollama for Mac ↗</a>, then click Refresh to download a vision model.</p>`}
     <h3>Desktop permissions</h3>
     <p>Allow ${config.packaged?'Open Dive':'your terminal or Python'} in System Settings. The sandbox works without these permissions.</p>
     ${rows}
     <p class="mac-tip">${review?'Use Fn with the function keys if they control media.':'After changing permissions, quit and reopen Open Dive. Guide needs only the first two.'}</p>
     <div class="mac-foot"><button id="mac-refresh" class="secondary">${icon('refresh')}Refresh</button>
       <button class="primary" data-dismiss>Done</button></div></div>`;
   const body=$('#mac-body');
   for(const button of body.querySelectorAll('[data-grant]')){
     button.onclick=async()=>{
       try{await api('mac',{permission:button.dataset.grant})}
       catch(e){toast(e.message)}
     };
   }
   $('#mac-refresh').onclick=async()=>{
     const next=await refresh();
     if(body.isConnected&&$('#modal').open){close();macSetup(next,refresh)}
   };
   if(!status.ollama)return;
   const pull=$('#mac-pull'), output=$('#mac-progress'), select=$('#mac-model');
   const visible=()=>body.isConnected&&$('#modal').open;
   async function monitor(job){
     while(visible()&&job.state==='running'){
       select.value=job.model;
       select.disabled=true;pull.textContent='Cancel';
       const pct=job.total?Math.min(100,Math.floor(100*job.completed/job.total)):0;
       output.textContent=pct?`Downloading ${job.model} · ${pct}%`:'Connecting to the model registry…';
       await new Promise(resolve=>setTimeout(resolve,850));
       if(!visible())return;
       job=await api('mac/model');
     }
     if(!visible())return;
     pull.textContent='Download';select.disabled=false;
     if(job.state==='complete'){
       output.textContent='Model installed. Refreshing…';
       await $('#mac-refresh').onclick();
     }else output.textContent=job.error||'Download cancelled.';
   }
   pull.onclick=async()=>{
     try{
       if(select.disabled){
         await api('mac/model',{cancel:true});output.textContent='Stopping download…';
       }else{
         select.disabled=true;
         await monitor(await api('mac/model',{model:select.value}));
       }
     }catch(e){output.textContent=e.message;select.disabled=false;pull.textContent='Download'}
   };
   if(status.download.state==='running')await monitor(status.download);
 }catch(e){
   if(here())marker.textContent=e.message;
   else toast(e.message);
 }
}
