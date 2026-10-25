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
    def test_draft_metadata_and_standard_fallback(self):
        r=self.create({'prompt':'A robot waving','preset':'draft'});j=json.loads(r.body)
        self.assertEqual(r.status_code,202);self.assertEqual((j['width'],j['height'],j['frames'],j['steps']),(320,192,9,8))
        self.assertNotIn('prompt',j);self.assertNotIn('path',j)
        j=json.loads(self.create({'prompt':'A robot waving'}).body);self.assertEqual((j['width'],j['frames'],j['steps']),(640,49,50))
    def test_client_cannot_invent_unbounded_presets(self):
        for bad in ['8192x8192',[],{},None]:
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

if __name__=='__main__':unittest.main()
