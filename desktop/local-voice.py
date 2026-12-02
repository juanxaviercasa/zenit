"""Fixed local speech models; bounded JSON IPC. No network during inference."""
import sys,json,base64,io,wave,pathlib
ROOT=pathlib.Path.home()/'.local/share/jarvis-voice'
def run(data):
 if not isinstance(data,dict):raise ValueError('Petición inválida')
 if data.get('kind')=='transcribe':
  audio=data.get('audio','')
  if not isinstance(audio,str) or len(audio)>11000000:raise ValueError('Audio demasiado grande')
  raw=base64.b64decode(audio,validate=True)
  if not raw or len(raw)>8000000:raise ValueError('Audio inválido')
  from faster_whisper import WhisperModel
  import av,numpy as np
  blocks=[];count=0
  with av.open(io.BytesIO(raw)) as container:
   resampler=av.audio.resampler.AudioResampler(format='s16',layout='mono',rate=16000)
   for frame in container.decode(audio=0):
    for converted in resampler.resample(frame):
     block=converted.to_ndarray().flatten();count+=len(block)
     if count>16000*65:raise ValueError('Máximo 65 segundos de audio')
     blocks.append(block)
   for converted in resampler.resample(None):
    block=converted.to_ndarray().flatten();count+=len(block)
    if count>16000*65:raise ValueError('Máximo 65 segundos de audio')
    blocks.append(block)
  if not blocks:raise ValueError('Audio vacío')
  samples=np.concatenate(blocks).astype(np.float32)/32768.0
  model_name='whisper-small' if (ROOT/'whisper-small-enabled').exists() else 'whisper-base'
  context=data.get('context','')
  if not isinstance(context,str) or len(context)>1000:raise ValueError('Contexto inválido')
  model=WhisperModel(str(ROOT/model_name),device='cpu',compute_type='int8',cpu_threads=4,local_files_only=True)
  profile_name=''
  try:
   profile_file=pathlib.Path.home()/'.config/jarvis/profile.json'
   if profile_file.stat().st_size<=8000:
    name=json.loads(profile_file.read_text()).get('preferredName','')
    if isinstance(name,str) and len(name)<=60:profile_name=name
  except (OSError,ValueError,TypeError):pass
  segments,_=model.transcribe(samples,language='es',beam_size=5,condition_on_previous_text=False,initial_prompt='Conversación en español. Perfiles: Sofía, Elon Musk, Dan Peña, Alex Hormozi, Tony Robbins, Euler. Usuario: '+profile_name+'. Docente de matemáticas y desarrollador web. Vocabulario: matemáticas, álgebra, geometría, cálculo, función, ecuación, potencia, exponente, fracción, derivada, integral, desarrollador web, desarrollo web, frontend, backend, HTML, CSS, JavaScript, TypeScript, React, API, base de datos, Kaggle, Qwen, Dolphin, Kali Linux. '+context)
  accepted=[s for s in segments if s.no_speech_prob<0.6 and s.avg_logprob>-1.0]
  return {'text':' '.join(s.text.strip() for s in accepted).strip(),'model':model_name,'uncertain':bool(accepted) and sum(s.avg_logprob for s in accepted)/len(accepted)<-0.8}
 if data.get('kind')=='speak':
  text=data.get('text')
  if not isinstance(text,str) or not text.strip() or len(text)>3000:raise ValueError('Máximo 3000 caracteres')
  from piper import PiperVoice
  from piper import SynthesisConfig
  voice_id=data.get('voice')
  if not voice_id:
   try:voice_id=json.loads((pathlib.Path.home()/'.config/jarvis/profile.json').read_text()).get('voiceId','female')
   except (OSError,ValueError,TypeError):voice_id='female'
  catalog=json.loads(pathlib.Path(__file__).with_name('voice-catalog.json').read_text())
  selected=next((v for v in catalog if v['id']==voice_id),None)
  if selected is None:raise ValueError('Voz no permitida')
  voice=PiperVoice.load(str(ROOT/selected['file']))
  synthesis=SynthesisConfig(speaker_id=selected.get('speaker'))
  output=io.BytesIO()
  with wave.open(output,'wb') as wav:voice.synthesize_wav(text,wav,syn_config=synthesis)
  return {'audio':base64.b64encode(output.getvalue()).decode(),'mime':'audio/wav'}
 raise ValueError('Operación desconocida')
if __name__=='__main__':
 try:
  raw=sys.stdin.read(11001000)
  if len(raw)>11000000:raise ValueError('Petición demasiado grande')
  print(json.dumps(run(json.loads(raw)),ensure_ascii=False))
 except Exception as e:
  print(type(e).__name__+': '+str(e),file=sys.stderr);sys.exit(1)
