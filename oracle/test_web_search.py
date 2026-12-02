import unittest
from unittest.mock import patch
from web_search import normalize,result_url,plain,search
class SearchTests(unittest.IsolatedAsyncioTestCase):
    def test_links_are_safe_and_never_fetched(self):
        for url in ['javascript:alert(1)','file:///etc/passwd','http://localhost/x','http://127.0.0.1/x','http://169.254.169.254/','https://name:password@example.com/','https://example.com:8443/','http://service.internal/']:
            self.assertIsNone(result_url(url))
        self.assertEqual(result_url('https://docs.python.org/3/#anchor'),'https://docs.python.org/3/')
    def test_markup_dedup_and_bounds(self):
        rows=[{'url':'https://example.com/'+str(i),'title':'<b>Fuente</b>','content':'<script>bad()</script>Texto '+('x'*2000)} for i in range(10)]
        sources=normalize({'results':[rows[0],rows[0],*rows[1:]]})
        self.assertEqual(len(sources),5);self.assertEqual(sources[0]['title'],'Fuente');self.assertNotIn('bad()',sources[0]['snippet']);self.assertEqual(len(sources[0]['snippet']),1000);self.assertFalse(sources[0]['pageOpened'])
    async def test_invalid_queries_do_not_contact_network(self):
        for query in ['', 'a','a'*301,'test\nquery',None]:
            with self.assertRaises(ValueError):await search(query)
    async def test_missing_configuration_is_explicit(self):
        with patch.dict('os.environ',{'JARVIS_SEARCH_URL':''}):
            with self.assertRaisesRegex(RuntimeError,'configurado'):await search('Python docs')
    async def test_search_uses_only_configured_origin_and_does_not_force_language(self):
        import httpx
        from unittest.mock import patch
        original=httpx.AsyncClient;calls=[]
        def handler(request):
            calls.append(request.url);self.assertEqual(request.url.host,'search.local');self.assertEqual(request.url.path,'/search');self.assertEqual(request.url.params['q'],'Python docs');self.assertNotIn('language',request.url.params)
            return httpx.Response(200,json={'results':[{'url':'https://docs.python.org/','title':'Docs','content':'Documentation'}]})
        def factory(**options):
            self.assertFalse(options['follow_redirects']);self.assertFalse(options['trust_env']);return original(transport=httpx.MockTransport(handler),**options)
        with patch.dict('os.environ',{'JARVIS_SEARCH_URL':'http://search.local'}),patch('web_search.httpx.AsyncClient',side_effect=factory):
            result=await search('Python docs')
        self.assertEqual(len(calls),1);self.assertEqual(len(result['sources']),1);self.assertFalse(result['sources'][0]['pageOpened'])
    def test_official_filter_rejects_impostor_domains(self):
        data={'results':[{'url':url,'title':'Firmware','content':'Text'} for url in ['https://samsung.com.evil.example/file','https://mirror.example/rom','https://www.samsung.com/support/','https://support.samsung.com/guide']]}
        sources=normalize(data,['samsung.com']);self.assertEqual(len(sources),2);self.assertTrue(all('samsung.com' in s['url'] for s in sources))
    async def test_unknown_brand_never_contacts_network(self):
        with self.assertRaises(ValueError):await search('phone updates','arbitrary')
