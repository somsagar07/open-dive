import {$,api,icon,toast} from './ui.js';

export function voice(onText){
 let recorder,ctx,stream,timer,working=false,generation=0;
 const mic=$('#mic'),hint=$('#hint');
 async function toggle(){
    if(working)return;
    if(recorder?.state==='recording'){recorder.stop();return}
    working=true;
    const id=++generation;
    try{
      stream=await navigator.mediaDevices.getUserMedia({audio:true});
      if(id!==generation){stream.getTracks().forEach(t=>t.stop());return}
      ctx=new AudioContext({sampleRate:16000});
      recorder=new MediaRecorder(stream);
      const chunks=[];
      recorder.ondataavailable=event=>chunks.push(event.data);
      recorder.onstop=async()=>{
        clearTimeout(timer);
        working=true;
        stream.getTracks().forEach(track=>track.stop());
        mic.classList.remove('recording');mic.innerHTML=icon('mic');
        if(id!==generation){await ctx.close();working=false;hint.textContent='Voice input';return}
        hint.textContent='Transcribing…';
        try{
          const data=await new Blob(chunks).arrayBuffer();
          const samples=(await ctx.decodeAudioData(data)).getChannelData(0);
          const audio=Int16Array.from(samples.subarray(0,480000),x=>Math.min(1,Math.max(x,-1))*32767);
          const result=await api('voice',audio);
          if(id===generation){if(result.text)onText(result.text);else toast('No speech detected.')}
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
 return {toggle,active:()=>working||recorder?.state==='recording',cancel(){
   generation++;
   if(recorder?.state==='recording')recorder.stop();
   stream?.getTracks().forEach(t=>t.stop());
 }};
}

// Partial transcripts can preview a reversible sandbox app switch only.
export function liveVoice(onStart,onFinal,onPartial=()=>{},onCancel=()=>{}){
 const button=$('#live'), preview=$('#transcript'), mic=$('#mic');
 let current=null;
 function stop(){
   const session=current;
   current=null;
   onCancel();
   session?.stream?.getTracks().forEach(track=>track.stop());
   session?.ctx?.close();
   button.setAttribute('aria-pressed','false');
   button.textContent='Live voice';
   mic.disabled=false;
   preview.hidden=true;
   preview.textContent='';
 }
 async function start(){
   if(current)return stop();
   const session=current={};
   button.setAttribute('aria-pressed','true');
   button.textContent='End live';
   mic.disabled=true;
   preview.hidden=false;
   preview.textContent='Connecting microphone…';
   try{
     const stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true}});
     if(session!==current){stream.getTracks().forEach(t=>t.stop());return}
     session.stream=stream;
     const ctx=session.ctx=new AudioContext({sampleRate:16000});
     await ctx.audioWorklet.addModule('/audio.js');
     if(session!==current)return;
     const node=new AudioWorkletNode(ctx,'voice-frames');
     ctx.createMediaStreamSource(stream).connect(node).connect(ctx.destination);
     await ctx.resume();
     if(session!==current)return;
     let frames=[],speaking=false,silence=0,voiced=0,partial=false,sequence=0;
     const listen=()=>preview.textContent='Listening · Speak a task, pause, resume or stop.';
     listen();
     async function transcribe(final){
       const id=sequence;
       const pcm=new Int16Array(frames.length*640);
       frames.forEach((frame,i)=>pcm.set(frame,i*640));
       if(final){
         preview.textContent='Transcribing…';
         frames=[];silence=voiced=0;speaking=false;
       }else partial=true;
       try{
         const {text}=await api('voice',pcm);
         if(current!==session||id!==sequence||(!final&&!speaking))return;
         if(final){
           listen();
           if(text.trim())onFinal(text.trim());else onCancel();
         }else if(text){preview.textContent=text+' …';onPartial(text.trim())}
       }catch(e){
         if(final&&current===session&&sequence===id){onCancel();listen();toast(e.message)}
       }finally{if(!final)partial=false}
     }
     node.port.onmessage=({data})=>{
       if(session!==current)return;
       const rms=Math.sqrt(data.reduce((sum,v)=>sum+v*v,0)/data.length);
       const loud=rms>320;
       frames.push(data);
       voiced=loud?voiced+1:0;
       if(!speaking){
         if(frames.length>9)frames.shift();
         if(voiced<3)return;
         speaking=true;sequence++;
         preview.textContent='Listening…';
         onStart();
       }
       silence=loud?0:silence+1;
       if(silence>=17||frames.length>=740)transcribe(true);
       else if(!partial&&frames.length%24===0)transcribe(false);
     };
     stream.getAudioTracks()[0].onended=()=>{if(current===session)stop()};
   }catch(e){
     if(current===session){stop();toast('Live voice needs a microphone and a browser with AudioWorklet support.')}
   }
 }
 return {start,stop,active:()=>!!current};
}
