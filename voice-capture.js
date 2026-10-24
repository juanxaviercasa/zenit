// Microphone samples are sent only while the user has an active voice call.
class JarvisPCM extends AudioWorkletProcessor {
 constructor(){super();this.packet=new Int16Array(320);this.index=0;this.phase=0;this.sum=0;this.count=0}
 process(inputs){
  const audio=inputs[0]?.[0];if(!audio)return true;
  for(const sample of audio){
   this.sum+=sample;this.count++;this.phase+=16000;
   if(this.phase>=sampleRate){
    this.phase-=sampleRate;const value=Math.max(-1,Math.min(1,this.sum/this.count));this.sum=0;this.count=0;
    this.packet[this.index++]=Math.round(value*(value<0?32768:32767));
    if(this.index===320){this.port.postMessage(this.packet.buffer,[this.packet.buffer]);this.packet=new Int16Array(320);this.index=0}
   }
  }
  return true;
 }
}
registerProcessor('jarvis-pcm',JarvisPCM);
