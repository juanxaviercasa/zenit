"""HTTP contract for music jobs; inference is tested separately in Kaggle."""
import importlib.util,os,tempfile,time,unittest,wave
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
import media_engine as engine
from music_backend import music_duration
class MusicApiTests(unittest.TestCase):
 def test_authenticated_job_reaches_downloadable_wav_and_rejects_oversize_duration(self):
  with tempfile.TemporaryDirectory() as directory:
   path=Path(directory)/'music.wav'
   with wave.open(str(path),'wb') as f:
    f.setnchannels(1);f.setsampwidth(2);f.setframerate(32000);f.writeframes(b'\0\0'*32000)
   with patch.dict(os.environ,{'JARVIS_ACCESS_KEY':'music-test-only'}),patch.object(engine,'PROFILE','music'),patch.object(engine,'load_music',lambda:None,create=True),patch.object(engine,'jobs',{}),patch.object(engine,'music_duration',music_duration,create=True),patch.object(engine,'generate_music',lambda job:path,create=True):
    with TestClient(engine.app) as client:
     self.assertEqual(client.post('/v1/media/jobs',json={'prompt':'piano'}).status_code,401)
     headers={'Authorization':'Bearer music-test-only'}
     self.assertEqual(client.post('/v1/media/jobs',headers=headers,json={'prompt':'piano','duration':600}).status_code,400)
     self.assertEqual(client.post('/v1/media/jobs',headers=headers,json={'prompt':'x'*501,'duration':3}).status_code,400)
     response=client.post('/v1/media/jobs',headers=headers,json={'prompt':'piano','duration':3});self.assertEqual(response.status_code,202);job=response.json();self.assertEqual(job['kind'],'music')
     for _ in range(30):
      state=client.get('/v1/media/jobs/'+job['id'],headers=headers).json()
      if state['status']=='completed':break
      time.sleep(.01)
     self.assertEqual(state['status'],'completed')
     result=client.get('/v1/media/jobs/'+job['id']+'/result',headers=headers);self.assertEqual(result.status_code,200);self.assertTrue(result.headers['content-type'].startswith('audio/wav'));self.assertEqual(result.content[:4],b'RIFF');self.assertTrue(result.headers['content-disposition'].endswith('.wav"'))

 def test_weights_are_loaded_by_serving_process(self):
  import asyncio
  called=[]
  with patch.object(engine,'PROFILE','music'),patch.object(engine,'load_music',lambda:called.append('loaded'),create=True):asyncio.run(engine.load_process_models())
  self.assertEqual(called,['loaded'])

 def test_health_does_not_advertise_unloaded_music(self):
  with patch.object(engine,'PROFILE','music'),patch.object(engine,'_music_model',None,create=True):
   self.assertEqual(engine.health().status_code,503)
