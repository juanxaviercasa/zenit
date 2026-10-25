import asyncio,json,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import media_engine as media
from ltx25_adapter import ltx_workflow,LTX_GRAPH
class Task:
 def add_done_callback(self,cb):pass
class LtxIntegrationTest(unittest.TestCase):
 def test_graph_matches_successful_gpu_run(self):
  self.assertEqual(LTX_GRAPH['75']['class_type'],'SaveVideo')
  graph=ltx_workflow('bell rings',123)
  self.assertEqual(graph['364']['inputs']['text'],'bell rings')
  self.assertEqual(graph['339']['inputs']['noise_seed'],123)
  self.assertEqual(graph['338']['inputs']['noise_seed'],123)
  self.assertEqual(graph['370']['inputs']['audio'],['358',0])
  self.assertEqual(graph['356']['inputs']['length'],97)
  self.assertNotEqual(LTX_GRAPH['364']['inputs']['text'],'bell rings')
 def test_job_has_video_kind_and_audio_metadata(self):
  async def body():return b'{"prompt":"A bell ringing"}'
  def create(c):c.close();return Task()
  with patch.object(media,'PROFILE','video_ltx'),patch.object(media,'jobs',{}),patch.object(media,'tasks',set()),patch.object(media.asyncio,'create_task',side_effect=create):
   response=asyncio.run(media.create_job(SimpleNamespace(body=body)))
  job=json.loads(response.body)
  self.assertEqual(response.status_code,202)
  self.assertEqual(job['kind'],'video');self.assertTrue(job['audio'])
  self.assertEqual((job['width'],job['height'],job['frames']),(640,384,97))
 def test_owned_mounts_and_validated_vram_settings(self):
  source=Path('ltx25_adapter.py').read_text()
  self.assertIn('juanxaviercasa/ltx25-video-audio-core',source)
  self.assertIn('juanxaviercasa/ltx25-gemma4-int8',source)
  self.assertIn("digest.hexdigest()==expected[source.name]['sha256']",source)
  self.assertNotIn('--disable-dynamic-vram',source)
  self.assertNotIn('selenagomezrealai',source)
if __name__=='__main__':unittest.main()
