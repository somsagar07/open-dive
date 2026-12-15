const paths = {
 layers:'M3 7l9-4 9 4-9 4z M3 12l9 4 9-4 M3 17l9 4 9-4',
 screen:'M3 4h18v13H3z M8 21h8m-4-4v4',
 box:'M12 2 2.8 7v10l9.2 5 9.2-5V7z M3 7l9 5 9-5M12 12v10M7.5 4.5l9.2 5',
 chart:'M4 4v16h16 M9 15v-4m5 4V5m5 10V8',
 gear:'M10 2h4l.65 2.35 2.01.85L19 4l2.5 3-1.35 2.1.6 2.1L23 12v2l-2.4 1-.8 2 1 2-3 2-2.1-1.05-1.3.55L14 22h-4l-.65-2.35-2.01-.85L5 20l-2.5-3 1.35-2.1-.6-2.1L1 12v-2l2.4-1 .8-2-1-2 3-2 2.1 1.05 1.3-.55z M15.5 12a3.5 3.5 0 1 1-7 0 3.5 3.5 0 0 1 7 0',
 down:'m6 9 6 6 6-6',up:'M12 20V4m-7 7 7-7 7 7',right:'m9 6 6 6-6 6',
 expand:'M8 4H4v4m12-4h4v4m0 8v4h-4M8 20H4v-4',
 refresh:'M4 10a8 8 0 1 1 1.1 6M4 4v6h6',
 undo:'M9 5 3 11l6 6M4 11h11a6 6 0 0 1 6 6v2',
 timer:'M20 14a8 8 0 1 1-16 0 8 8 0 0 1 16 0M10 2h4m-2 12 3-4M18 8l2-2',
 activity:'M2 12h5L10 3l4 18 3-9h5',
 compose:'M11 4H5a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h13a2 2 0 0 0 2-2v-6M9 15l1-4L19 2l3 3-9 9z',
 mic:'M9 5a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0zM5 10v2a7 7 0 0 0 14 0v-2m-7 9v3',
 wifi:'M2 8q10-9 20 0M5.5 12q6.5-6 13 0M9 16q3-3 6 0m-3 3v.2',
 battery:'M2 7h18v10H2zM22 11v2M5 10h12v4H5z',
 pause:'M8 5v14m8-14v14', play:'M6 4v16l13-8z', stop:'M6 6h12v12H6z',
 folder:'M2 6q0-2 2-2h5l2.5 3H20q2 0 2 2v9q0 2-2 2H4q-2 0-2-2z M2 10h20',
 note:'M5 3h14q2 0 2 2v9l-7 7H5q-2 0-2-2V5q0-2 2-2M14 21v-7h7M7 8h9M7 12h4',
 calc:'M5 3h14v18H5zM8 7h8M9 11h.5m5 0h.5M9 15h.5m5 0h.5',
 task:'M3 6l2 2 4-5m3 3h9M3 13l2 2 4-5m3 3h9M3 20h18',
 sun:'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 1v2m0 18v2M1 12h2m18 0h2M4 4l1.5 1.5m13 13L20 20M20 4l-1.5 1.5m-13 13L4 20',
 cursor:'M4 3l16 10-7 1-4 7z',
 x:'M6 6l12 12M6 18 18 6', check:'M4 12l5 5L20 6',add:'M5 12h14M12 5v14',
 arrow:'M5 12h14m-6-6 6 6-6 6',download:'M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5',
 eye:'M2 12q10-16 20 0-10 16-20 0M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
 copy:'M8 8h13v13H8zM4 16H3V3h13v1'
}
export const icon = name => `<svg width="20" height="20" viewBox="0 0 24 24" fill="${['cursor','stop','play'].includes(name)?'currentColor':'none'}" stroke="currentColor" stroke-width="${name==='pause'?3:1.8}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[name]}"/></svg>`;
export const $ = selector=>document.querySelector(selector);
export const esc = value=>String(value).replace(/[&<>"']/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export function logo(model){
 if(model.toLowerCase().startsWith('qwen')||model.toLowerCase().startsWith('ollama/qwen')) return `<svg class="model-icon" width="26" height="26" viewBox="-18 -18 36 36" aria-hidden="true">${[0,120,240].map(a=>`<path transform="rotate(${a})" fill="#7658f5" d="M-11 -4 -5 -15H6L12 -5H7L3.5 -11H-2.5L-6 -4 -2 3H-7Z"/>`).join('')}</svg>`;
 return `<span class="model-icon">${icon(model==='rules'?'task':'box')}</span>`;
}
export const apps = {Files:'folder',Notes:'note',Tasks:'task',Calculator:'calc',Appearance:'sun'};
export function appIcon(name) {
 const content = {
 Files:'<path fill="#67cfff" d="M2 11Q2 7 6 7H19L24 12H42Q46 12 46 16V37Q46 42 42 42H6Q2 42 2 37Z"/><rect x="6" y="15" width="36" height="20" rx="2" fill="#efefff"/><rect x="2" y="18" width="44" height="24" rx="4" fill="url(#Files)"/>',
 Notes:'<rect x="3" y="3" rx="10" width="42" height="42" fill="#fff"/><path fill="url(#Notes)" d="M3 16V12Q3 3 13 3H35Q45 3 45 13V16Z"/><path d="M9 22H39M9 29H38M9 36H28" stroke="#b6b3b0" stroke-width="1.8"/>',
 Tasks:'<rect x="3" y="3" rx="10" width="42" height="42" fill="url(#Tasks)"/><path d="M12 25L21 33 37 15" stroke="white" stroke-width="5" stroke-linecap="round" stroke-linejoin="round" fill="none"/>',
 Calculator:'<rect x="4" y="3" width="40" height="42" rx="10" fill="url(#Calculator)"/><rect x="10" y="8" width="28" height="9" rx="3" fill="#20263a"/><path stroke="white" d="M14 24H15M24 24H25M14 35H15M24 35H25" stroke-width="7.5" stroke-linecap="round"/><rect x="31" y="20" width="8" height="19" rx="4" fill="#ffab4a"/>',
 Appearance:'<rect x="3" y="3" rx="10" width="42" height="42" fill="url(#Appearance)"/><circle cx="32" cy="16" r="5" fill="#fff6b2"/><path d="M6 33L18 18 35 39H12Q6 39 6 33" fill="#fff"/><path d="M20 39L32 26 42 35Q40 39 35 39" fill="#dfd9ff"/>'
 };
 const colors = {Files:['#72dbff','#1783ff'],Notes:['#ffe276','#ffb711'],Tasks:['#71e4c6','#00b290'],Calculator:['#9198aa','#3e475e'],Appearance:['#f69fd9','#6254fc']}[name];
 return `<svg viewBox="0 0 48 48"><defs><linearGradient id="${name}" x2="0" y2="1"><stop stop-color="${colors[0]}"/><stop offset="1" stop-color="${colors[1]}"/></linearGradient></defs>${content[name]}</svg>`;
}
export async function api(route, body={},keepalive=false) {
 const binary=body instanceof Int16Array;
 const res=await fetch('/api/'+route,{method:'POST',keepalive,headers:{'Content-Type':binary?'application/octet-stream':'application/json','X-Open-Dive':$('meta[name=token]').content},body:binary?body:JSON.stringify(body)});
 const data=await res.json();
 if(!res.ok) throw new Error(data.error || 'Reconnect to the local server.');
 return data;
}
let toastId;
export function toast(text){
 $('#toast').hidden=false; $('#toast').textContent=text;
 clearTimeout(toastId);toastId=setTimeout(()=>$('#toast').hidden=true,3800);
}
export function modal(title,html) {
 $('#modalContent').innerHTML=`<div class="panel-head"><h2>${esc(title)}</h2><button class="icon" title="Close" data-dismiss>${icon('x')}</button></div><div class="body">${html}</div>`;
 $('#modal').showModal();
}
export function close(){ $('#modal').close(); }
document.addEventListener('click',event=>{
 if(event.target.closest('[data-dismiss]')||event.target===$('#modal'))close();
});
export function download(name,data) {
 const link=document.createElement('a');
 link.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
 link.download=name;link.click();setTimeout(()=>URL.revokeObjectURL(link.href),5000);
}
