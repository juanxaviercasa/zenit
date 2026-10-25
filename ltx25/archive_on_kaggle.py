"""CPU-only materialization for Kaggle's native Notebook Output -> Dataset flow.
No credentials, network calls or model inference. Keep each output below 20 GB.
"""
import hashlib,json,pathlib,time
PART=globals().get('ARCHIVE_PART','core')
FILES={
 'LTX-2.5-Distilled-Q4_K_M.gguf':15687639488,
 'gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors':15372969374,
 'ltx-2.5-video-vae-conv-bf16.safetensors':1452269922,
 'ltx-2.5-audio-vae-bf16.safetensors':364866540,
 'ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors':995778752,
}
assert PART in ['core','encoder']
selected={k:v for k,v in FILES.items() if k.startswith('gemma4')==(PART=='encoder')}
assert sum(selected.values())<20_000_000_000
root=pathlib.Path('/kaggle/working');manifest=[]
for name,size in selected.items():
 matches=[p for p in pathlib.Path('/kaggle/input').rglob(name) if p.is_file() and p.stat().st_size==size]
 assert len(matches)==1,'Missing or ambiguous source: '+name
 source=matches[0];target=root/name;digest=hashlib.sha256();total=0;last=0;t=time.monotonic()
 with source.open('rb') as incoming,target.open('wb') as outgoing:
  while chunk:=incoming.read(8*1024**2):
   outgoing.write(chunk);digest.update(chunk);total+=len(chunk)
   if total-last>=1024**3:print('ARCHIVING',name,total,'/',size,flush=True);last=total
 assert total==size
 manifest.append({'name':name,'bytes':total,'sha256':digest.hexdigest()})
 print('ARCHIVED',name,'seconds',round(time.monotonic()-t),flush=True)
(root/'archive-manifest.json').write_text(json.dumps({'part':PART,'sourceDataset':'selenagomezrealai/ltx-2-5-gguf-q4-complete-stack','sourceVersion':1,'files':manifest,'validatedInference':'juanxaviercasa/jarvis-ltx25-audio-video-probe version 3'},indent=2))
(root/'README.txt').write_text('JARVIS private archive. Model: Lightricks LTX-2.5; community GGUF DiT. Original LTX-2.x Community License applies. This archive does not relicense the weights. See included license and SHA-256 manifest.\n')
if 'MODEL_LICENSE' in globals():(root/'LICENSE-LTX-2.5.txt').write_text(MODEL_LICENSE)
print('CPU_ARCHIVE_COMPLETE',PART,sum(selected.values()),flush=True)
