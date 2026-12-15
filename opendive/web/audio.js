// Send mono 40 ms frames from a 16 kHz AudioContext, even with the tab in the background.
class VoiceFrames extends AudioWorkletProcessor {
  constructor(){
    super();
    this.frame=new Int16Array(640);
    this.offset=0;
  }
  process(inputs){
    for(const sample of inputs[0]?.[0]||[]){
      this.frame[this.offset++]=Math.min(1,Math.max(-1,sample))*32767;
      if(this.offset===this.frame.length){
        this.port.postMessage(this.frame);
        this.offset=0;
      }
    }
    return true;
  }
}
registerProcessor('voice-frames', VoiceFrames);
