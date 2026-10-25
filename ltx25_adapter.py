# Workflow: Comfy-Org/workflow_templates @ 67984637, MIT (ltx25/WORKFLOW-LICENSE.txt).
"""LTX-2.5 adapter: fixed validated graph, owned datasets, SHA-256 preflight."""
import copy
import json
import time
import subprocess
import sys
from pathlib import Path
import requests

LTX_GRAPH = {'370': {'class_type': 'CreateVideo', 'inputs': {'images': ['374', 0], 'audio': ['358', 0], 'fps': 24.0}}, '340': {'class_type': 'LTXVConcatAVLatent', 'inputs': {'video_latent': ['348', 0], 'audio_latent': ['367', 1]}}, '395': {'class_type': 'ManualSigmas', 'inputs': {'sigmas': '0.85, 0.7250, 0.4219, 0.0'}}, '348': {'class_type': 'LTXVLatentUpsampler', 'inputs': {'samples': ['367', 0], 'upscale_model': ['371', 0], 'vae': ['385', 0]}}, '358': {'class_type': 'LTXVAudioVAEDecode', 'inputs': {'samples': ['369', 1], 'audio_vae': ['386', 0]}}, '341': {'class_type': 'KSamplerSelect', 'inputs': {'sampler_name': 'euler_ancestral'}}, '391': {'class_type': 'LTXVDualCFGGuider', 'inputs': {'model': ['384', 0], 'positive': ['365', 0], 'negative': ['365', 1], 'video_cfg': 1.0, 'audio_cfg': 1.0}}, '368': {'class_type': 'SamplerCustomAdvanced', 'inputs': {'noise': ['338', 0], 'guider': ['391', 0], 'sampler': ['341', 0], 'sigmas': ['395', 0], 'latent_image': ['340', 0]}}, '338': {'class_type': 'RandomNoise', 'inputs': {'noise_seed': 42}}, '367': {'class_type': 'LTXVSeparateAVLatent', 'inputs': {'av_latent': ['344', 0]}}, '369': {'class_type': 'LTXVSeparateAVLatent', 'inputs': {'av_latent': ['368', 0]}}, '374': {'class_type': 'VAEDecodeTiled', 'inputs': {'samples': ['369', 0], 'vae': ['385', 0], 'tile_size': 256, 'overlap': 64, 'temporal_size': 32, 'temporal_overlap': 8}}, '344': {'class_type': 'SamplerCustomAdvanced', 'inputs': {'noise': ['339', 0], 'guider': ['388', 0], 'sampler': ['352', 0], 'sigmas': ['404', 0], 'latent_image': ['377', 0]}}, '404': {'class_type': 'ManualSigmas', 'inputs': {'sigmas': '1.0, 0.99375, 0.9875, 0.98125, 0.975, 0.909375, 0.725, 0.421875, 0.0'}}, '388': {'class_type': 'LTXVDualCFGGuider', 'inputs': {'model': ['384', 0], 'positive': ['365', 0], 'negative': ['365', 1], 'video_cfg': 1.0, 'audio_cfg': 1.0}}, '352': {'class_type': 'KSamplerSelect', 'inputs': {'sampler_name': 'euler_ancestral'}}, '339': {'class_type': 'RandomNoise', 'inputs': {'noise_seed': 42}}, '365': {'class_type': 'LTXVConditioning', 'inputs': {'positive': ['364', 0], 'negative': ['373', 0], 'frame_rate': 24.0}}, '377': {'class_type': 'LTXVConcatAVLatent', 'inputs': {'video_latent': ['356', 0], 'audio_latent': ['366', 0]}}, '364': {'class_type': 'CLIPTextEncode', 'inputs': {'clip': ['387', 0], 'text': 'A close-up of a small brass bell on a wooden table. A hand gently rings the bell twice. Clear metallic bell ringing is audible, with quiet room ambience. Static camera, soft daylight, realistic motion. No music, no text.'}}, '373': {'class_type': 'CLIPTextEncode', 'inputs': {'clip': ['387', 0], 'text': 'pc game, console game, video game, cartoon, childish, ugly'}}, '356': {'class_type': 'EmptyLTXVLatentVideo', 'inputs': {'width': 320, 'height': 192, 'length': 97, 'batch_size': 1}}, '366': {'class_type': 'LTXVEmptyLatentAudio', 'inputs': {'audio_vae': ['386', 0], 'frames_number': 97, 'frame_rate': 24, 'batch_size': 1}}, '371': {'class_type': 'LatentUpscaleModelLoader', 'inputs': {'model_name': 'ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors'}}, '384': {'class_type': 'UnetLoaderGGUF', 'inputs': {'unet_name': 'LTX-2.5-Distilled-Q4_K_M.gguf'}}, '385': {'class_type': 'VAELoader', 'inputs': {'vae_name': 'ltx-2.5-video-vae-conv-bf16.safetensors'}}, '386': {'class_type': 'VAELoader', 'inputs': {'vae_name': 'ltx-2.5-audio-vae-bf16.safetensors'}}, '387': {'class_type': 'CLIPLoader', 'inputs': {'clip_name': 'gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors', 'type': 'ltxv', 'device': 'default'}}, '75': {'class_type': 'SaveVideo', 'inputs': {'video': ['370', 0], 'filename_prefix': 'jarvis-ltx25-bell', 'format': 'auto', 'codec': 'auto'}}}

def ltx_workflow(prompt, seed):
    graph=copy.deepcopy(LTX_GRAPH)
    graph['364']['inputs']['text']=prompt
    for key in ('338','339'):graph[key]['inputs']['noise_seed']=seed
    graph['75']['inputs']['filename_prefix']='jarvis-ltx25'
    return graph

def prepare_ltx(command, processes, check_stop, report=None):
    report=report or (lambda message: None)
    report('Preparando LTX-2.5 y verificando los datasets propios (unos 34 GB)')
    """Isolated LTX-2.5 audio/video probe. No tunnel, credentials or paid services.
    Uses only the two owned datasets and verifies SHA-256 before inference.
    """
    import json, os, pathlib, subprocess, sys, time, urllib.request, threading, shutil, hashlib
    OUT=pathlib.Path('/kaggle/working'); ROOT=pathlib.Path('/kaggle/temp/jarvis-ltx25'); ROOT.mkdir(parents=True,exist_ok=True)
    COMFY='7cebca52227c63b4180ceed448cbd7ad22903b6d'
    GGUF='6ea2651e7df66d7585f6ffee804b20e92fb38b8a'
    TEMPLATE='67984637eefcd4825dcf5c134e39034785be1682'
    PROMPT=os.environ.get('JARVIS_LTX25_PROMPT','A close-up of a small brass bell on a wooden table. A hand gently rings the bell twice. Clear metallic bell ringing is audible, with quiet room ambience. Static camera, soft daylight, realistic motion. No music, no text.')
    assert 1<=len(PROMPT)<=5000,'Prompt must contain 1..5000 characters'
    def run(args,**kwargs):subprocess.run(args,check=True,**kwargs)
    def clone(url,rev,dest):
     if not dest.exists():run(['git','clone','--no-checkout',url,str(dest)])
     run(['git','-C',str(dest),'checkout','--detach',rev])
    def api(path,data=None):
     request=urllib.request.Request('http://127.0.0.1:8188'+path,data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json'})
     with urllib.request.urlopen(request,timeout=30) as r:return json.load(r)
    print('PREFLIGHT',flush=True)
    VERIFY_ONLY=False
    print('RAM',pathlib.Path('/proc/meminfo').read_text().splitlines()[:3],flush=True)
    DATASETS=['juanxaviercasa/ltx25-video-audio-core','juanxaviercasa/ltx25-gemma4-int8']
    roots=[];expected={}
    for ref in DATASETS:
     options=[pathlib.Path('/kaggle/input/datasets')/ref,pathlib.Path('/kaggle/input')/ref.split('/')[-1]]
     source_root=next((p for p in options if p.is_dir()),None)
     assert source_root,'Attach the owned dataset: '+ref
     roots.append(source_root)
     manifest=json.loads((source_root/'archive-manifest.json').read_text())
     for record in manifest['files']:expected[record['name']]=record
    required={
     'diffusion_models/LTX-2.5-Distilled-Q4_K_M.gguf':15687639488,
     'text_encoders/gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors':15372969374,
     'vae/ltx-2.5-video-vae-conv-bf16.safetensors':1452269922,
     'vae/ltx-2.5-audio-vae-bf16.safetensors':364866540,
     'latent_upscale_models/ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors':995778752,
    }
    found={}
    for rel,size in required.items():
     candidates=[p for root in roots for p in root.rglob(pathlib.Path(rel).name) if p.is_file() and p.stat().st_size==size]
     assert candidates,'Missing or mismatched mounted checkpoint: '+rel
     found[rel]=candidates[0]
     assert expected[pathlib.Path(rel).name]['bytes']==size,'Manifest mismatch'
    print('MOUNTED_WEIGHTS_OK',json.dumps({k:str(v) for k,v in found.items()}),flush=True)
    if VERIFY_ONLY:
     report=[]
     for rel,source in found.items():
      digest=hashlib.sha256()
      with source.open('rb') as incoming:
       while chunk:=incoming.read(8*1024**2):digest.update(chunk)
      assert digest.hexdigest()==expected[source.name]['sha256'],'SHA-256 mismatch: '+source.name
      report.append({'file':source.name,'bytes':source.stat().st_size,'sha256':digest.hexdigest()})
      print('OWNED_SHA256_OK',source.name,flush=True)
     (OUT/'ltx25-owned-datasets-validation.json').write_text(json.dumps({'datasets':DATASETS,'files':report,'gpuUsed':False},indent=2))
     print('OWNED_DATASETS_VERIFIED',flush=True)
    if not VERIFY_ONLY:
     run(['nvidia-smi','--query-gpu=name,memory.total','--format=csv'])
     import torch
     assert torch.cuda.is_available(),'GPU required'
     assert torch.cuda.get_device_properties(0).total_memory>=14*1024**3,'At least a T4 required'
     # Stage sequentially on local scratch: mmap over Kaggle input storage is slow.
     stage=ROOT/'weights';stage.mkdir(exist_ok=True)
     assert shutil.disk_usage(ROOT).free>sum(required.values())+2*1024**3,'Insufficient scratch storage'
     for rel,source in list(found.items()):
      target=stage/rel;target.parent.mkdir(parents=True,exist_ok=True)
      written=0;last=0;digest=hashlib.sha256()
      with source.open('rb') as incoming,target.open('wb') as outgoing:
       while chunk:=incoming.read(8*1024**2):
        check_stop()
        outgoing.write(chunk);digest.update(chunk);written+=len(chunk)
        if written-last>=1024**3:
         print('STAGING',rel,written,'/',required[rel],flush=True);last=written
      assert target.stat().st_size==required[rel],'Incomplete staging'
      assert digest.hexdigest()==expected[source.name]['sha256'],'Staged SHA-256 mismatch'
      found[rel]=target
      print('STAGED',rel,flush=True); report('Modelos LTX verificados: '+rel)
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

    log=open('/kaggle/working/comfy.log','w',buffering=1)
    process=subprocess.Popen([sys.executable,'main.py','--listen','127.0.0.1','--port','8188','--lowvram','--disable-pinned-memory','--reserve-vram','2','--force-fp16','--disable-auto-launch','--preview-method','none'],cwd=app,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    processes.append(process)
    for _ in range(180):
        check_stop()
        if process.poll() is not None:raise RuntimeError('LTX: ComfyUI terminó durante el arranque')
        try:
            response=requests.get('http://127.0.0.1:8188/object_info',timeout=5)
            response.raise_for_status();info=response.json()
            required={node['class_type'] for node in LTX_GRAPH.values()}
            if not required.issubset(info):raise RuntimeError('LTX: faltan nodos '+str(required-set(info)))
            report('LTX-2.5 listo: video con audio, 640 × 384, unos 4 segundos')
            return ['ltx-2.5-distilled-q4-audio-video']
        except requests.RequestException:time.sleep(2)
    raise TimeoutError('LTX: ComfyUI no respondió al arranque')
