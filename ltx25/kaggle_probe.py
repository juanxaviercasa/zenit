"""Isolated LTX-2.5 audio/video probe. No tunnel, credentials or paid services.
Reuses mounted public Kaggle weights; does not download duplicate checkpoints.
"""
import json, os, pathlib, subprocess, sys, time, urllib.request, threading, shutil
OUT=pathlib.Path('/kaggle/working'); ROOT=pathlib.Path('/kaggle/temp/jarvis-ltx25'); ROOT.mkdir(parents=True,exist_ok=True)
COMFY='7cebca52227c63b4180ceed448cbd7ad22903b6d'
GGUF='6ea2651e7df66d7585f6ffee804b20e92fb38b8a'
TEMPLATE='67984637eefcd4825dcf5c134e39034785be1682'
PROMPT='A close-up of a small brass bell on a wooden table. A hand gently rings the bell twice. Clear metallic bell ringing is audible, with quiet room ambience. Static camera, soft daylight, realistic motion. No music, no text.'
def run(args,**kwargs):subprocess.run(args,check=True,**kwargs)
def clone(url,rev,dest):
 if not dest.exists():run(['git','clone','--no-checkout',url,str(dest)])
 run(['git','-C',str(dest),'checkout','--detach',rev])
def api(path,data=None):
 request=urllib.request.Request('http://127.0.0.1:8188'+path,data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json'})
 with urllib.request.urlopen(request,timeout=30) as r:return json.load(r)
print('PREFLIGHT',flush=True)
run(['nvidia-smi','--query-gpu=name,memory.total','--format=csv'])
import torch
assert torch.cuda.is_available(),'GPU required'
assert torch.cuda.get_device_properties(0).total_memory>=14*1024**3,'At least a T4 required'
print('RAM',pathlib.Path('/proc/meminfo').read_text().splitlines()[:3],flush=True)
required={
 'diffusion_models/LTX-2.5-Distilled-Q4_K_M.gguf':15687639488,
 'text_encoders/gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors':15372969374,
 'vae/ltx-2.5-video-vae-conv-bf16.safetensors':1452269922,
 'vae/ltx-2.5-audio-vae-bf16.safetensors':364866540,
 'latent_upscale_models/ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors':995778752,
}
found={}
for rel,size in required.items():
 candidates=[p for p in pathlib.Path('/kaggle/input').rglob(pathlib.Path(rel).name) if p.is_file() and p.stat().st_size==size]
 assert candidates,'Missing or mismatched mounted checkpoint: '+rel
 found[rel]=candidates[0]
print('MOUNTED_WEIGHTS_OK',json.dumps({k:str(v) for k,v in found.items()}),flush=True)
# Stage sequentially on local scratch: mmap over Kaggle input storage is slow.
stage=ROOT/'weights';stage.mkdir(exist_ok=True)
assert shutil.disk_usage(ROOT).free>sum(required.values())+2*1024**3,'Insufficient scratch storage'
for rel,source in list(found.items()):
 target=stage/rel;target.parent.mkdir(parents=True,exist_ok=True)
 written=0;last=0
 with source.open('rb') as incoming,target.open('wb') as outgoing:
  while chunk:=incoming.read(8*1024**2):
   outgoing.write(chunk);written+=len(chunk)
   if written-last>=1024**3:
    print('STAGING',rel,written,'/',required[rel],flush=True);last=written
 assert target.stat().st_size==required[rel],'Incomplete staging'
 found[rel]=target
 print('STAGED',rel,flush=True)
app=ROOT/'ComfyUI';clone('https://github.com/comfyanonymous/ComfyUI.git',COMFY,app)
clone('https://github.com/city96/ComfyUI-GGUF.git',GGUF,app/'custom_nodes'/'ComfyUI-GGUF')
# Preserve Kaggle's CUDA torch build. Install the remaining pinned upstream dependencies.
req=(app/'requirements.txt').read_text().splitlines()
filtered=[x for x in req if not x.strip().startswith(('torch','torchsde','torchvision','torchaudio'))]
(ROOT/'requirements.txt').write_text('\n'.join(filtered)+'\ngguf==0.17.1\nsentencepiece\ntorchsde\n')
run([sys.executable,'-m','pip','install','-r',str(ROOT/'requirements.txt')])
for rel,source in found.items():
 target=app/'models'/rel;target.parent.mkdir(parents=True,exist_ok=True)
 if not target.exists():target.symlink_to(source)
log=open(OUT/'ltx25-comfy.log','w',buffering=1)
process=subprocess.Popen([sys.executable,'main.py','--listen','127.0.0.1','--port','8188','--lowvram','--disable-dynamic-vram','--disable-cuda-malloc','--disable-pinned-memory','--force-fp16','--disable-auto-launch','--preview-method','none','--output-directory',str(OUT/'ltx25-output')],cwd=app,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
def mirror_comfy():
 for line in process.stdout:
  log.write(line)
  if any(word in line.lower() for word in ('error','exception','%|','loaded','loading','gguf','memory','prompt executed')):
   print('COMFY',line.rstrip()[-800:],flush=True)
thread=threading.Thread(target=mirror_comfy,daemon=True);thread.start()
try:
 for _ in range(180):
  if process.poll() is not None:raise RuntimeError('ComfyUI startup failed; see ltx25-comfy.log')
  try:info=api('/object_info');break
  except Exception:time.sleep(2)
 else:raise TimeoutError('ComfyUI startup timeout')
 url=f'https://raw.githubusercontent.com/Comfy-Org/workflow_templates/{TEMPLATE}/templates/video_ltx2_5_t2v.json'
 template=json.load(urllib.request.urlopen(url,timeout=30));(OUT/'ltx25-reference-template.json').write_text(json.dumps(template))
 sub=template['definitions']['subgraphs'][0];links={x['id']:x for x in sub['links']}
 keep={370,340,395,348,358,341,391,368,338,367,369,374,344,404,388,352,339,365,377,364,373,356,366,371,384,385,386,387}
 overrides={
 370:{'fps':24},395:{'sigmas':'0.85, 0.7250, 0.4219, 0.0'},
 341:{'sampler_name':'euler_ancestral'},391:{'video_cfg':1.,'audio_cfg':1.},338:{'noise_seed':42},
 374:{'tile_size':256,'overlap':64,'temporal_size':32,'temporal_overlap':8},
 404:{'sigmas':'1.0, 0.99375, 0.9875, 0.98125, 0.975, 0.909375, 0.725, 0.421875, 0.0'},
 388:{'video_cfg':1.,'audio_cfg':1.},352:{'sampler_name':'euler_ancestral'},339:{'noise_seed':42},
 365:{'frame_rate':24.},364:{'text':PROMPT},373:{'text':'pc game, console game, video game, cartoon, childish, ugly'},
 356:{'width':320,'height':192,'length':97,'batch_size':1},366:{'frames_number':97,'frame_rate':24,'batch_size':1},
 371:{'model_name':'ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors'},
 384:{'unet_name':'LTX-2.5-Distilled-Q4_K_M.gguf'},
 385:{'vae_name':'ltx-2.5-video-vae-conv-bf16.safetensors'},386:{'vae_name':'ltx-2.5-audio-vae-bf16.safetensors'},
 387:{'clip_name':'gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors','type':'ltxv','device':'default'},
 }
 graph={}
 for n in sub['nodes']:
  ident=n['id']
  if ident not in keep:continue
  kind={384:'UnetLoaderGGUF'}.get(ident,n['type'])
  assert kind in info,'Missing ComfyUI node '+kind
  inputs={}
  for pin in n.get('inputs',[]):
   link=links.get(pin.get('link'))
   if link and link['origin_id'] in keep:inputs[pin['name']]=[str(link['origin_id']),link['origin_slot']]
  inputs.update(overrides.get(ident,{}))
  # Catch schema drift before GPU allocation rather than silently using wrong widgets.
  schema=info[kind]['input'].get('required',{})
  for name,spec in schema.items():
   if name not in inputs:
    if len(spec)>1 and isinstance(spec[1],dict) and 'default' in spec[1]:inputs[name]=spec[1]['default']
    else:raise RuntimeError(f'Missing required input {kind}.{name}')
  graph[str(ident)]={'class_type':kind,'inputs':inputs}
 graph['75']={'class_type':'SaveVideo','inputs':{'video':['370',0],'filename_prefix':'jarvis-ltx25-bell','format':'auto','codec':'auto'}}
 (OUT/'ltx25-api-workflow.json').write_text(json.dumps(graph,indent=2))
 reply=api('/prompt',{'prompt':graph});print('QUEUE',json.dumps(reply),flush=True);pid=reply['prompt_id']
 started=time.monotonic()
 while time.monotonic()-started<3600:
  history=api('/history/'+pid).get(pid)
  if history:
   (OUT/'ltx25-result.json').write_text(json.dumps(history,indent=2))
   if history.get('status',{}).get('status_str')=='error':raise RuntimeError('Generation failed; see ltx25-result.json')
   print('GENERATION_COMPLETE',json.dumps(history.get('outputs',{})),flush=True);break
  if process.poll() is not None:raise RuntimeError('ComfyUI exited during generation')
  print('GENERATING elapsed_seconds',int(time.monotonic()-started),flush=True);time.sleep(30)
 else:raise TimeoutError('Generation exceeded one hour')
finally:
 process.terminate()
 try:process.wait(timeout=30)
 except subprocess.TimeoutExpired:process.kill();process.wait()
 thread.join(timeout=5)
 log.close()
print('GPU_PROCESS_STOPPED',flush=True)
# Structural validation is separate from human visual/audio quality assessment.
import av
results=[]
for movie in (OUT/'ltx25-output').rglob('*.mp4'):
 with av.open(str(movie)) as container:
  video=container.streams.video;audio=container.streams.audio
  assert len(video)==1 and len(audio)>=1,'Expected both video and audio tracks'
  results.append({'file':str(movie.relative_to(OUT)),'width':video[0].width,'height':video[0].height,'video_frames':video[0].frames,'audio_sample_rate':audio[0].rate,'duration_seconds':container.duration/av.time_base if container.duration else None})
assert results,'No MP4 output'
(OUT/'ltx25-media-validation.json').write_text(json.dumps({'structural_validation':results,'visual_and_audio_review':'pending'},indent=2))
print('AUDIO_VIDEO_TRACKS_OK',json.dumps(results),flush=True)
