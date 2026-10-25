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
        j=json.loads(self.create({'prompt':'A robot waving'}).body);self.assertEqual((j['width'],j['frames'],j['steps']),(640,17,20))
    def test_client_cannot_invent_unbounded_presets(self):
        for bad in ['8192x8192',[],{},None]:
            self.assertEqual(self.create({'prompt':'x','preset':bad}).status_code,400)
if __name__=='__main__':unittest.main()
