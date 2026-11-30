"""Credential precedence, isolation and public boundaries; no real keys/network."""
import asyncio
from dataclasses import asdict
from email.message import Message
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from procurement_poc.credentials import CredentialStore, CredentialConfigurationError, current_credentials
from procurement_poc.model_config import ModelConfig, ModelConfigStore
from procurement_poc.model_runtime import configured_model, invoke_with_model_config
from procurement_poc.server.http import handler_for
from procurement_poc.web_search import WebSearch


class CredentialTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.env = self.root / '.env'
        self.store = ModelConfigStore(self.root / 'checkpoints.sqlite3')
        self.store.credentials = CredentialStore(self.root / 'checkpoints.credentials.json', self.env)
        self.config = ModelConfig(provider='openai', model='test-model', api_key_env='OPENAI_API_KEY')
        self.store.save(asdict(self.config))
        self.patchenv = patch.dict(os.environ, {}, clear=True)
        self.patchenv.start(); self.addCleanup(self.patchenv.stop)

    def test_precedence_persistence_permissions_and_removal_fallback(self):
        c = self.store.credentials
        self.env.write_text('export OPENAI_API_KEY="dotenv-only" # comment\n')
        self.assertEqual(c.resolve('OPENAI_API_KEY'), ('dotenv-only','dotenv'))
        os.environ['OPENAI_API_KEY'] = 'environment-only'
        self.assertEqual(c.resolve('OPENAI_API_KEY'), ('environment-only','environment'))
        c.save_openai('saved-only')
        reloaded = CredentialStore(c.path, self.env)
        self.assertEqual(reloaded.resolve('OPENAI_API_KEY'), ('saved-only','saved'))
        self.assertEqual(c.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(c.require_model(ModelConfig('openai','test',api_key_env='CUSTOM_OPENAI_KEY')), 'saved-only')
        public = ModelConfigStore.public(self.config, c)
        self.assertEqual(public['credential_source'],'saved')
        self.assertNotIn('saved-only',json.dumps(public))
        self.assertNotIn('saved-only',json.dumps(asdict(self.store.load())))
        reloaded.save_openai(None)
        self.assertEqual(c.resolve('OPENAI_API_KEY'), ('environment-only','environment'))
        del os.environ['OPENAI_API_KEY']
        self.assertEqual(c.resolve('OPENAI_API_KEY'), ('dotenv-only','dotenv'))
        self.env.write_text('OPENAI_API_KEY=changed-dotenv\n')
        self.assertEqual(c.resolve('OPENAI_API_KEY'), ('changed-dotenv','dotenv'))

    def test_literal_dotenv_values_and_safe_validation_errors(self):
        c = self.store.credentials
        self.env.write_text("OPENAI_API_KEY='literal-$VALUE'\nUNRELATED=ignored\n")
        self.assertEqual(c.resolve('OPENAI_API_KEY')[0], 'literal-$VALUE')
        self.env.write_text('OPENAI_API_KEY= # deliberately unset\n')
        self.assertEqual(c.resolve('OPENAI_API_KEY'), ('','missing'))
        self.env.write_text('OPENAI_API_KEY="unterminated-sensitive-value\n')
        with self.assertRaises(CredentialConfigurationError) as caught: c.require_model(self.config)
        self.assertNotIn('sensitive-value',str(caught.exception))
        for value in ['',42,True,{},'test value','test\nvalue']:
            with self.assertRaises(ValueError): c.save_openai(value)
        self.assertFalse(c.path.exists())
        self.assertEqual(c.status()['source'],'unavailable')
        c.save_openai('saved-only')
        self.assertEqual(c.require_model(self.config),'saved-only')

    def test_no_key_error_and_non_openai_provider_boundaries(self):
        with self.assertRaisesRegex(CredentialConfigurationError,'OpenAI configuration is required'):
            self.store.credentials.require_model(ModelConfig('openai','test'))
        self.assertEqual(self.store.credentials.require_model(ModelConfig('ollama','test')), '')
        self.store.credentials.save_openai('saved-only')
        with self.assertRaises(CredentialConfigurationError):
            self.store.credentials.require_model(ModelConfig('anthropic','test',api_key_env='ANTHROPIC_API_KEY'))
        with self.assertRaises(CredentialConfigurationError):
            self.store.credentials.require_model(ModelConfig('anthropic','test',api_key_env='OPENAI_API_KEY'))

    async def test_model_consumes_key_without_serializing_it_and_sanitizes_authentication_failure(self):
        self.store.credentials.save_openai('synthetic-secret')
        class AuthenticationError(Exception): status_code = 401
        class Model:
            def with_structured_output(self,*args,**kwargs): return self
            async def ainvoke(self,*args,**kwargs): raise AuthenticationError('provider echoed synthetic-secret')
        with patch('procurement_poc.model_runtime.init_chat_model',return_value=Model()) as factory:
            model=configured_model(asdict(self.config),credentials=self.store.credentials)
            self.assertEqual(factory.call_args.kwargs['api_key'],'synthetic-secret')
            with self.assertRaises(CredentialConfigurationError) as caught:
                await model.with_structured_output(dict).ainvoke('test')
            self.assertNotIn('synthetic-secret',str(caught.exception))
            self.assertIn('key was rejected',str(caught.exception))
        self.assertNotIn('synthetic-secret',repr(self.store.load()))

    async def test_concurrent_agent_model_and_search_credentials_are_scoped_and_not_returned(self):
        keys=[]
        stores=[CredentialStore(self.root / f'{i}.credentials.json',self.env) for i in range(2)]
        for i,c in enumerate(stores): c.save_openai(f'secret-{i}')
        class Model:
            async def ainvoke(self,*args,**kwargs): return SimpleNamespace(content='OK')
        def factory(**kwargs): keys.append(kwargs['api_key']);return Model()
        def transport(url,key,body):
            keys.append(key)
            return {'output':[{'type':'web_search_call','action':{'sources':[{'url':'https://example.org','content':'source'}]}}]}
        class Hub:
            async def invoke(inner,*args):
                await asyncio.sleep(0)
                await configured_model(asdict(self.config)).ainvoke('test')
                return await WebSearch('openai',transport).search('public test')
        with patch('procurement_poc.model_runtime.init_chat_model',side_effect=factory):
            results=await asyncio.gather(*(invoke_with_model_config(Hub(),'test',{},'','',asdict(self.config),credentials=c) for c in stores))
        self.assertCountEqual(keys,['secret-0','secret-0','secret-1','secret-1'])
        for value in ['secret-0','secret-1']: self.assertNotIn(value,json.dumps(results))
        self.assertIsNone(current_credentials().path)

    def request(self,path,payload=None,origin=None,content_type='application/json'):
        supervisor=SimpleNamespace(model_config=self.store)
        handler=object.__new__(handler_for(supervisor,SimpleNamespace()))
        handler.path=path;handler.headers=Message()
        handler.headers['Host']='127.0.0.1:8000';handler.headers['Content-Type']=content_type
        if origin: handler.headers['Origin']=origin
        responses=[];handler._json=lambda status,body:responses.append((status,body))
        handler._payload=lambda:payload
        if payload is None:handler.do_GET()
        else:handler.do_POST()
        return responses[0]

    def test_http_key_save_is_write_only_and_preflight_rejects_missing_configuration(self):
        status,body=self.request('/api/chat/stream',{'message':'Source laptops','conversation_id':'test'})
        self.assertEqual(status,409);self.assertEqual(body['code'],'model_configuration_required')
        self.assertIn('OpenAI configuration is required',body['error'])
        status,body=self.request('/api/credentials/openai',{'api_key':'synthetic-secret'},origin='http://127.0.0.1:8000')
        self.assertEqual(status,200);self.assertTrue(body['openai_credential']['saved'])
        status,body=self.request('/api/model-config')
        self.assertTrue(body['credential_settings_supported']);self.assertEqual(body['config']['credential_source'],'saved')
        self.assertTrue(body['public_research']['credential_configured']);self.assertNotIn('synthetic-secret',json.dumps(body))
        self.assertNotIn('synthetic-secret',self.store.path.read_bytes().decode('utf-8',errors='ignore'))
        self.assertEqual(self.request('/api/credentials/openai',{'api_key':None})[0],200)
        self.assertFalse(self.request('/api/model-config')[1]['openai_credential']['configured'])

    def test_http_rejects_cross_origin_non_json_and_invalid_secret_without_overwrite(self):
        self.store.credentials.save_openai('original')
        for origin,content_type in [('https://unrelated.example','application/json'),(None,'text/plain')]:
            self.assertEqual(self.request('/api/credentials/openai',{'api_key':'overwrite'},origin,content_type)[0],403)
        for payload in [{'api_key':42},{'api_key':''},{'api_key':'changed','extra':1}]:
            self.assertEqual(self.request('/api/credentials/openai',payload)[0],400)
        self.assertEqual(self.store.credentials.resolve('OPENAI_API_KEY')[0],'original')

    def test_settings_remains_available_to_repair_invalid_dotenv_or_saved_configuration(self):
        self.env.write_text('TAVILY_API_KEY="unterminated-private-value\n')
        status,body=self.request('/api/model-config')
        self.assertEqual(status,200);self.assertTrue(body['credential_settings_supported'])
        self.assertEqual(body['public_research']['provider'],'invalid configuration')
        self.assertNotIn('private-value',json.dumps(body))
        self.store.credentials.path.write_text('{invalid-saved-private-value')
        status,body=self.request('/api/model-config')
        self.assertEqual(status,200);self.assertEqual(body['openai_credential']['source'],'unavailable')
        self.assertTrue(body['openai_credential']['saved'])
        self.assertNotIn('private-value',json.dumps(body))
        self.assertEqual(self.request('/api/credentials/openai',{'api_key':'replacement'})[0],200)
        self.assertEqual(self.store.credentials.require_model(self.config),'replacement')

    async def test_dotenv_tavily_fallback_and_explicit_missing_provider_do_not_use_openai_key(self):
        self.env.write_text('TAVILY_API_KEY=dotenv-tavily\n')
        search=WebSearch(credentials=self.store.credentials)
        self.assertEqual(search.provider,'tavily');self.assertEqual(search.configuration()['credential_source'],'dotenv')
        self.env.unlink();self.store.credentials.save_openai('saved-openai')
        self.assertEqual(search.provider,'openai')
        with self.assertRaisesRegex(RuntimeError,'not configured'):
            await WebSearch('tavily',credentials=self.store.credentials).search('query')

    async def test_real_graph_restores_approval_with_rotated_key_and_keeps_secrets_out_of_checkpoints_and_traces(self):
        from procurement_poc.dynamic_graph import DynamicWorkflowGraph, OutcomeAssessment
        from procurement_poc.trace_store import WorkflowTraceStore
        from support.workflow import _ModelDouble, _HubDouble, _agent, _plan, _step, _result
        model = _ModelDouble([_plan(_step('one'))], [OutcomeAssessment(decision='complete',reason='Evidence returned.')])
        hub = _HubDouble([_agent()]); keys=[]
        def factory(**kwargs): keys.append(kwargs['api_key']);return model
        self.store.credentials.save_openai('first-private-key')
        trace = WorkflowTraceStore(self.root / 'trace.sqlite3')
        runner = DynamicWorkflowGraph(hub,self.store,str(self.store.path))
        with patch('procurement_poc.model_runtime.init_chat_model',side_effect=factory):
            initial = [event async for event in runner.stream('Return registered evidence',run_id='credential-run')]
            self.assertEqual(_result(initial)['status'],'awaiting_plan_approval');self.assertEqual(hub.invocations,[])
            self.store.credentials.save_openai('rotated-private-key')
            reloaded = ModelConfigStore(self.store.path);reloaded.credentials.dotenv_path=self.env
            resumed = DynamicWorkflowGraph(hub,reloaded,str(self.store.path))
            final = [event async for event in resumed.stream_resume('credential-run',{'approved':True,'expected_interrupt_id':_result(initial)['interrupt_id']})]
        self.assertEqual(_result(final)['status'],'completed');self.assertEqual(len(hub.invocations),1)
        self.assertEqual(keys[0],'first-private-key');self.assertTrue(all(key=='rotated-private-key' for key in keys[1:]))
        for event in initial+final:trace.record_event(event,'credential-conversation')
        exported=json.dumps(trace.get_conversation_trace('credential-conversation'))
        for secret in ['first-private-key','rotated-private-key']:
            self.assertNotIn(secret,exported)
            for file in self.root.glob('*.sqlite3*'):self.assertNotIn(secret.encode(),file.read_bytes())
