import asyncio,json,unittest
from types import SimpleNamespace
from unittest.mock import patch
import media_engine as media
class Task:
    def add_done_callback(self,cb):pass
class VideoPresetTest(unittest.TestCase):
    def request(self,data):
        async def body():return json.dumps(data).encode()
        return SimpleNamespace(body=body)
    def create(self,data):
        def task(coroutine):coroutine.close();return Task()
        with patch.object(media,'PROFILE','video'),patch.object(media,'jobs',{}),patch.object(media,'tasks',set()),patch.object(media.asyncio,'create_task',side_effect=task):
            return asyncio.run(media.create_job(self.request(data)))
    def test_reference_metadata_and_default(self):
        r=self.create({'prompt':'A robot waving'});j=json.loads(r.body)
        self.assertEqual(r.status_code,202)
        self.assertEqual((j['width'],j['height'],j['frames'],j['steps']),(1280,704,49,20))
        self.assertNotIn('prompt',j);self.assertNotIn('path',j)
    def test_client_cannot_invent_unbounded_presets(self):
        for bad in ['draft','8192x8192',[],{},None]:
            self.assertEqual(self.create({'prompt':'x','preset':bad}).status_code,400)

class CheckpointStagingTest(unittest.TestCase):
    def test_copy_reuse_and_no_partial_output(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);source=root/'t5.pth';source.write_bytes(b'checkpoint')
            target=media.stage_video_checkpoint(source,root/'cache')
            self.assertEqual(target.read_bytes(),source.read_bytes())
            with patch.object(Path,'open',side_effect=AssertionError('must reuse')):
                self.assertEqual(media.stage_video_checkpoint(source,root/'cache'),target)
            self.assertFalse(list((root/'cache').glob('*.partial')))
    def test_insufficient_disk_fails_before_copy(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/'t5.pth';source.write_bytes(b'x')
            with patch.object(media.shutil,'disk_usage',return_value=SimpleNamespace(free=0)):
                with self.assertRaisesRegex(RuntimeError,'espacio temporal'):
                    media.stage_video_checkpoint(source,Path(folder)/'cache')

class ReferenceGraphTest(unittest.TestCase):
    def test_graph_matches_official_sampler_and_latent_settings(self):
        from pathlib import Path
        reference=json.loads(Path(__file__).with_name('wan-reference-workflow.json').read_text())
        by_type={n['type']:n for n in reference['nodes']}
        official=by_type['KSampler']['widgets_values']
        graph=media.wan_reference_workflow('reference prompt',123,49)
        sampler=graph['3']['inputs']
        self.assertEqual((sampler['steps'],sampler['cfg'],sampler['sampler_name'],sampler['scheduler']),tuple(official[2:6]))
        self.assertEqual(graph['48']['inputs']['shift'],by_type['ModelSamplingSD3']['widgets_values'][0])
        latent=graph['55']['inputs']
        self.assertEqual((latent['width'],latent['height'],latent['length']),(1280,704,49))
        self.assertNotIn('start_image',latent)
        self.assertEqual(graph['57']['inputs']['fps'],24.0)
        self.assertEqual(graph['37']['inputs']['weight_dtype'],'default')
        self.assertEqual(graph['38']['inputs']['type'],'wan')
        self.assertEqual(graph['58']['class_type'],'SaveVideo')

if __name__=='__main__':unittest.main()
