import {$,api,icon,toast} from './ui.js';

export function voice(onText){
 let recorder,ctx,stream,timer,working=false;
 const mic=$('#mic'),hint=$('#hint');
 async function toggle(){
    if(working)return;
    if(recorder?.state==='recording'){recorder.stop();return}
    working=true;
    try{
      stream=await navigator.mediaDevices.getUserMedia({audio:true});
      ctx=new AudioContext({sampleRate:16000});
      recorder=new MediaRecorder(stream);
      const chunks=[];
      recorder.ondataavailable=event=>chunks.push(event.data);
      recorder.onstop=async()=>{
        clearTimeout(timer);
        working=true;
        stream.getTracks().forEach(track=>track.stop());
        mic.classList.remove('recording');mic.innerHTML=icon('mic');
        hint.textContent='Transcribing…';
        try{
          const data=await new Blob(chunks).arrayBuffer();
          const samples=(await ctx.decodeAudioData(data)).getChannelData(0);
          const audio=Int16Array.from(samples.subarray(0,480000),x=>Math.min(1,Math.max(x,-1))*32767);
          const result=await api('voice',audio);
          if(result.text)onText(result.text);else toast('No speech detected.');
        }catch(e){toast(e.message)}
        finally{
          await ctx.close();working=false;hint.textContent='Voice input';mic.title='Dictate a task';
        }
      };
      recorder.start();
      timer=setTimeout(()=>{if(recorder.state==='recording')recorder.stop()},29500);
      mic.classList.add('recording');mic.innerHTML=icon('stop');mic.title='End recording';
      hint.textContent='Listening…';
    }catch(e){
      stream?.getTracks().forEach(track=>track.stop());ctx?.close();
      toast('Microphone unavailable. Check your browser’s audio permissions.');
    }finally{working=false}
 }
 return {toggle,active:()=>working||recorder?.state==='recording'};
}
