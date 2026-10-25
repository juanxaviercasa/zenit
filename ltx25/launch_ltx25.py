"""Launch the private, owned LTX-2.5 notebook using the local Kaggle credential.
No administrative token is ever placed in notebook code. Refuse duplicate runs.
"""
import argparse,json,pathlib,urllib.request
OWNER='juanxaviercasa'
SLUG='jarvis-ltx25-audio-video'
DATASETS=['juanxaviercasa/ltx25-video-audio-core','juanxaviercasa/ltx25-gemma4-int8']
def main():
 p=argparse.ArgumentParser();p.add_argument('--prompt',required=True);p.add_argument('--preflight',action='store_true');args=p.parse_args()
 assert 1<=len(args.prompt)<=5000
 token=(pathlib.Path.home()/'.kaggle/access_token').read_text().strip()
 def rpc(method,payload):
  r=urllib.request.Request('https://api.kaggle.com/v1/kernels.KernelsApiService/'+method,data=json.dumps(payload).encode(),headers={'Authorization':'Bearer '+token,'Content-Type':'application/json','User-Agent':'kaggle-api/2.0'})
  with urllib.request.urlopen(r,timeout=60) as result:return json.load(result)
 state=rpc('GetKernelSessionStatus',{'userName':OWNER,'kernelSlug':SLUG})
 if state.get('status')=='RUNNING':raise RuntimeError('A session is already running. Wait for completion or stop it first.')
 script=pathlib.Path(__file__).with_name('kaggle_probe.py').read_text()
 prefix='import os\nos.environ["JARVIS_LTX25_PROMPT"]='+repr(args.prompt)+'\n'
 if args.preflight:prefix+='os.environ["JARVIS_LTX25_PREFLIGHT_ONLY"]="1"\n'
 notebook=json.loads(pathlib.Path(__file__).with_name('jarvis-ltx25-audio-video.ipynb').read_text())
 notebook['cells'][1]['source']=(prefix+script).splitlines(True)
 payload={'slug':OWNER+'/'+SLUG,'newTitle':SLUG,'text':json.dumps(notebook),'language':'python','kernelType':'notebook','isPrivate':True,'enableGpu':not args.preflight,'enableInternet':not args.preflight,'datasetDataSources':DATASETS,'sessionTimeoutSeconds':5400,'kernelExecutionType':'SAVE_AND_RUN_ALL'}
 if not args.preflight:payload['machineShape']='NvidiaTeslaT4'
 result=rpc('SaveKernel',payload)
 print(json.dumps({'url':result['url'],'version':result['versionNumber'],'gpu':not args.preflight},ensure_ascii=False))
if __name__=='__main__':main()
