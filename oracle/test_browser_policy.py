import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock
from browser_policy import install_search_policy
class Params(SimpleNamespace):
 def model_copy(self,update):return Params(**(vars(self)|update))
class PolicyTests(unittest.IsolatedAsyncioTestCase):
 async def test_context_and_result_bounds(self):
  original=AsyncMock(return_value='upstream');action=SimpleNamespace(function=original,description='Search')
  tools=SimpleNamespace(registry=SimpleNamespace(registry=SimpleNamespace(actions={'search_page':action})))
  install_search_policy(tools,lambda **kw:kw)
  session=SimpleNamespace(get_current_page_url=AsyncMock(return_value='https://example.com/a'))
  for chars,results,wantchars,wantresults in [(150,25,1400,5),(99999,0,2400,1)]:
   p=Params(pattern=str(chars),regex=False,case_sensitive=False,css_scope=None,context_chars=chars,max_results=results)
   self.assertEqual(await action.function(params=p,browser_session=session),'upstream')
   forwarded=original.await_args.kwargs['params'];self.assertEqual(forwarded.context_chars,wantchars);self.assertEqual(forwarded.max_results,wantresults);self.assertEqual(p.context_chars,chars)
 async def test_repetition_is_task_and_page_scoped(self):
  original=AsyncMock(return_value='evidence');action=SimpleNamespace(function=original,description='Search')
  tools=SimpleNamespace(registry=SimpleNamespace(registry=SimpleNamespace(actions={'search_page':action})))
  install_search_policy(tools,lambda **kw:kw)
  session=SimpleNamespace(get_current_page_url=AsyncMock(return_value='https://example.com/a'))
  p=Params(pattern='exists',regex=False,case_sensitive=False,css_scope=None,context_chars=150,max_results=25)
  for _ in range(2):self.assertEqual(await action.function(params=p,browser_session=session),'evidence')
  blocked=await action.function(params=p,browser_session=session);self.assertIn('repetida detenida',blocked['extracted_content']);self.assertEqual(original.await_count,2)
  session.get_current_page_url.return_value='https://example.com/b'
  self.assertEqual(await action.function(params=p,browser_session=session),'evidence')
if __name__=='__main__':unittest.main()
