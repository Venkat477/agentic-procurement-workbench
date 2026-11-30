"""Public search provider contracts. No network calls in this suite."""
import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request
from procurement_poc.web_search import WebSearch, public_url, NoRedirect

class WebSearchTests(unittest.IsolatedAsyncioTestCase):
    async def test_tavily_returns_dated_citations_and_discards_nonpublic_sources(self):
        calls=[]
        def transport(url,key,body):
            calls.append((url,body))
            return {'results':[{'url':'https://official.example.org/rules','title':'Official rules','content':'Actual retrieved excerpt'},
                {'url':'http://127.0.0.1/secret','content':'private'}, {'url':'javascript:alert(1)'}]}
        with patch.dict('os.environ',{'TAVILY_API_KEY':'test-only'}):
            result=await WebSearch('tavily',transport).search('public requirements')
        self.assertEqual(len(result['sources']),1);self.assertTrue(result['sources'][0]['retrieved_at'])
        self.assertEqual(result['sources'][0]['excerpt'],'Actual retrieved excerpt')
        self.assertFalse(result['summary_is_model_generated'])
        self.assertEqual(calls[0][0],'https://api.tavily.com/search');self.assertEqual(calls[0][1]['query'],'public requirements')
        self.assertNotIn('test-only',json.dumps(result))

    async def test_openai_requires_actual_search_and_keeps_synthesis_separate_from_excerpt(self):
        calls=[]
        response={'status':'completed','output':[{'type':'web_search_call','action':{'sources':[{'url':'https://official.example.org/rules'}]}},
            {'type':'message','content':[{'type':'output_text','text':'Model synthesis','annotations':[{'type':'url_citation','url':'https://official.example.org/rules','title':'Original authority'}]}]}]}
        def transport(url,key,body): calls.append(body);return response
        with patch.dict('os.environ',{'OPENAI_API_KEY':'test-only','PROCUREMENT_WEB_SEARCH_KEY_ENV':'OPENAI_API_KEY'}):
            result=await WebSearch('openai',transport,source_reader=lambda _: {'excerpt':'', 'retrieval_status':'unavailable'}).search('public requirements')
            self.assertEqual(calls[0]['tools'],[{'type':'web_search'}]);self.assertEqual(calls[0]['tool_choice'],'required')
            self.assertFalse(calls[0]['store']);self.assertTrue(result['summary_is_model_generated'])
            self.assertEqual(result['sources'][0]['excerpt'],'');self.assertEqual(result['sources'][0]['title'],'Original authority')
            response['output']=response['output'][1:]
            with self.assertRaisesRegex(RuntimeError,'no executed search'): await WebSearch('openai',transport,source_reader=lambda _: {'excerpt':'', 'retrieval_status':'unavailable'}).search('query')
            response['status']='incomplete'
            with self.assertRaisesRegex(RuntimeError,'did not complete'): await WebSearch('openai',transport,source_reader=lambda _: {'excerpt':'', 'retrieval_status':'unavailable'}).search('query')

    async def test_missing_credentials_empty_results_bad_provider_and_oversize_query_fail_explicitly(self):
        with patch.dict('os.environ',{},clear=True):
            with self.assertRaisesRegex(RuntimeError,'not configured'): await WebSearch().search('query')
            with self.assertRaisesRegex(ValueError,'Unsupported'): WebSearch('unsupported')
        with patch.dict('os.environ',{'TAVILY_API_KEY':'test-only'}):
            with self.assertRaisesRegex(RuntimeError,'no usable'): await WebSearch('tavily',lambda *_:{'results':[]}).search('query')
            with self.assertRaises(ValueError): await WebSearch('tavily').search('x'*601)

    async def test_openai_fetches_only_three_source_excerpts_and_accounts_for_search_model_usage(self):
        from procurement_poc.model_runtime import invoke_with_model_config
        fetched=[]
        def reader(url):
            fetched.append(url)
            return {'excerpt':'Actual page text', 'retrieval_status':'retrieved_excerpt', 'excerpt_origin':'source_page'}
        def transport(*_):
            return {'status':'completed','usage':{'input_tokens':5,'output_tokens':3,'total_tokens':8},
                    'output':[{'type':'web_search_call','action':{'sources':[{'url':f'https://authority.example.org/{i}'} for i in range(5)]}}]}
        search=WebSearch('openai',transport,reader)
        class Hub:
            async def invoke(self,*_): return await search.search('public requirements')
        with patch.dict('os.environ',{'OPENAI_API_KEY':'test-only','PROCUREMENT_WEB_SEARCH_KEY_ENV':'OPENAI_API_KEY'}):
            result=await invoke_with_model_config(Hub(),'search',{},'','',{})
        self.assertEqual(len(fetched),3)
        sources=result['__agent_result__']['sources']
        self.assertEqual([s['retrieval_status'] for s in sources],['retrieved_excerpt']*3+['citation_only']*2)
        calls=result['__agent_observability__']['model_calls']
        self.assertEqual(len(calls),1); self.assertEqual(calls[0]['usage']['total_tokens'],8)

    def test_source_links_and_redirects_cannot_forward_credentials_to_private_hosts(self):
        for url in ['file:///etc/passwd','http://localhost/path','http://10.0.0.1','http://[::1]','https://user:password@example.com','http://metadata.google.internal','javascript:alert(1)']:
            with self.subTest(url=url),self.assertRaises(ValueError): public_url(url)
        self.assertEqual(public_url('https://regulator.example.org/rules'),'https://regulator.example.org/rules')
        self.assertIsNone(NoRedirect().redirect_request(Request('https://api.openai.com',headers={'Authorization':'Bearer test-only'}),None,302,'redirect',{},'https://elsewhere.example'))

    def test_http_error_is_closed_and_redacts_provider_body(self):
        body=io.BytesIO(b'provider response containing private data')
        error=HTTPError('https://api.openai.com',401,'key test-only',{},body)
        with patch('procurement_poc.web_search.build_opener') as factory:
            factory.return_value.open.side_effect=error
            with self.assertRaisesRegex(RuntimeError,'HTTP 401') as caught: WebSearch._post('https://api.openai.com','test-only',{})
        self.assertTrue(body.closed);self.assertNotIn('test-only',str(caught.exception));self.assertNotIn('private data',str(caught.exception))
