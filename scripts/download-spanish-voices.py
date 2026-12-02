import concurrent.futures,urllib.request,json,pathlib,hashlib,time
root=pathlib.Path.home()/'.local/share/jarvis-voice';root.mkdir(parents=True,exist_ok=True)
catalog=json.load(urllib.request.urlopen('https://huggingface.co/rhasspy/piper-voices/raw/main/voices.json',timeout=30))
ids=['es_ES-sharvard-medium','es_MX-ald-medium','es_MX-claude-high','es_ES-carlfm-x_low','es_ES-mls_10246-low','es_ES-mls_9972-low']
def get(key):
 for source,meta in catalog[key]['files'].items():
  target=root/(key+'-MODEL-CARD' if source.endswith('MODEL_CARD') else pathlib.Path(source).name)
  if target.exists() and hashlib.md5(target.read_bytes()).hexdigest()==meta['md5_digest']:continue
  temp=target.with_name(target.name+'.download')
  for attempt in range(3):
   try:
    digest=hashlib.md5()
    with urllib.request.urlopen('https://huggingface.co/rhasspy/piper-voices/resolve/main/'+source+'?download=true',timeout=45) as response,temp.open('wb') as output:
     while block:=response.read(1024*1024):output.write(block);digest.update(block)
    if digest.hexdigest()!=meta['md5_digest']:raise ValueError('Checksum incorrecto')
    temp.replace(target);break
   except Exception:
    if attempt==2:raise
    time.sleep(3)
 print(key+' instalado y verificado',flush=True)
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:list(pool.map(get,ids))
print('Catálogo español completo',flush=True)
