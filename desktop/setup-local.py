"""Install optional local speech from official upstream models."""
import pathlib,subprocess,sys,venv,json,urllib.request,hashlib,argparse
p=argparse.ArgumentParser();p.add_argument('--voice',choices=['argentina','mexico','espana'],default='argentina');a=p.parse_args()
r=pathlib.Path.home()/'.local/share/jarvis-voice';r.mkdir(parents=True,exist_ok=True);venv.create(r/'venv',with_pip=True)
python=r/'venv'/('Scripts/python.exe' if sys.platform=='win32' else 'bin/python')
subprocess.run([str(python),'-m','pip','install','piper-tts==1.3.0','faster-whisper==1.2.1','huggingface-hub'],check=True)
key={'argentina':'es_AR-daniela-high','mexico':'es_MX-claude-high','espana':'es_ES-sharvard-medium'}[a.voice]
c=json.load(urllib.request.urlopen('https://huggingface.co/rhasspy/piper-voices/raw/main/voices.json',timeout=60))
for source,meta in c[key]['files'].items():
 target=r/(key+'-MODEL-CARD' if source.endswith('MODEL_CARD') else pathlib.Path(source).name)
 if target.exists() and hashlib.md5(target.read_bytes()).hexdigest()==meta['md5_digest']:continue
 temp=target.with_suffix(target.suffix+'.download');d=hashlib.md5()
 with urllib.request.urlopen('https://huggingface.co/rhasspy/piper-voices/resolve/main/'+source,timeout=90) as response,temp.open('wb') as output:
  while block:=response.read(1048576):output.write(block);d.update(block)
 if d.hexdigest()!=meta['md5_digest']:raise ValueError('Modelo no verificado')
 temp.replace(target)
subprocess.run([str(python),'-c','from huggingface_hub import snapshot_download; import sys; snapshot_download("Systran/faster-whisper-small",local_dir=sys.argv[1])',str(r/'whisper-small')],check=True)
(r/'whisper-small-enabled').touch()
f=pathlib.Path.home()/'.config/jarvis/profile.json';f.parent.mkdir(parents=True,exist_ok=True)
if not f.exists():
 f.write_text(json.dumps({'preferredName':'Usuario','roles':[],'assistantId':'sofia','voiceId':{'argentina':'female','mexico':'mx_claude','espana':'female_es'}[a.voice]},ensure_ascii=False),encoding='utf-8');f.chmod(0o600)
print('Instalación terminada. Reinicia Zenit.')
