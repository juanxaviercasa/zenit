import os,asyncio,json,unittest
from unittest.mock import patch
os.environ.setdefault('JARVIS_ACCESS_KEY','test-key')
import router_server as router
from starlette.requests import Request

def request(body):
 data=json.dumps(body).encode()
 async def receive():return {'type':'http.request','body':data,'more_body':False}
 return Request({'type':'http','method':'POST','path':'/v1/chat/jobs','headers':[]},receive)

class JobTests(unittest.IsolatedAsyncioTestCase):
 async def asyncSetUp(self):
  router.chat_jobs.clear();router.generation_lock=asyncio.Lock()
 async def test_background_idempotency_and_bounded_lock(self):
  gate=asyncio.Event();calls=[]
  async def infer(fn,body):calls.append(body);await gate.wait();return {'choices':[{'message':{'content':'done'}}]}
  body={'messages':[{'role':'user','content':'repair'}]};i='a'*32
  with patch.object(router.asyncio,'to_thread',side_effect=infer):
   r=await router.start_chat_job(i,request(body));self.assertEqual(r.status_code,202)
   await asyncio.sleep(0)
   self.assertEqual((await router.get_chat_job(i))['status'],'running')
   self.assertEqual((await router.start_chat_job(i,request(body))).status_code,202)
   self.assertEqual((await router.start_chat_job(i,request({'messages':[{'role':'user','content':'different'}]}))).status_code,409)
   self.assertEqual((await router.start_chat_job('b'*32,request(body))).status_code,429)
   gate.set();await router.chat_jobs[i]['task']
   self.assertEqual(len(calls),1);self.assertFalse(router.generation_lock.locked())
   self.assertEqual((await router.get_chat_job(i))['result']['choices'][0]['message']['content'],'done')
   self.assertEqual((await router.start_chat_job(i,request(body))).status_code,202)
   router.chat_jobs[i]['finished_at']-=601
   self.assertEqual((await router.get_chat_job(i)).status_code,404)
 async def test_errors_release_lock_and_keep_auth_on_job_routes(self):
  body={'messages':[{'role':'user','content':'repair'}]}
  with patch.object(router.asyncio,'to_thread',side_effect=ValueError('bad context')):
   await router.start_chat_job('c'*32,request(body));await router.chat_jobs['c'*32]['task']
  j=await router.get_chat_job('c'*32);self.assertEqual(j['status'],'error');self.assertEqual(j['code'],400);self.assertFalse(router.generation_lock.locked())
  self.assertEqual((await router.start_chat_job('../bad',request(body))).status_code,400)
  self.assertEqual((await router.start_chat_job('d'*32,request({'messages':[]}))).status_code,400)
  from fastapi.testclient import TestClient
  with TestClient(router.app) as client:
   self.assertEqual(client.get('/v1/chat/jobs/'+'c'*32).status_code,401)
   self.assertEqual(client.post('/v1/chat/jobs/'+'d'*32,json=body).status_code,401)

if __name__=='__main__':unittest.main()
