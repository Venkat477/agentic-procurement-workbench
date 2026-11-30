"""Trace 767bf4b3 regressions: typed intake, bounded repair, persisted recovery."""
import asyncio
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from procurement_poc.model_runtime import (ResearchOutputError, StructuredResearchModel,
    invoke_with_model_config, observed_model_call, _invocation_config, _invocation_model_calls)
from procurement_poc.procurement_research import ProcurementRequirementsResearcher, ProcurementRFPAuthor
from procurement_poc.research_contracts import RequirementField, ProcurementBrief, ResearchPlan, compile_brief
from procurement_poc.registry import build_demo_hub
from procurement_poc.trace_store import WorkflowTraceStore
from support.research import cases, brief_for, field, SearchDouble, ModelDouble, RESEARCH, generic_plan
from support.workflow import _Harness, _ModelDouble, _result, OutcomeAssessment


class StructuredDouble:
    """Exercise the real structured adapter, including raw malformed responses and usage."""
    def __init__(self, invalid=1):
        self.invalid = invalid
        self.calls = []

    def with_structured_output(self, schema, **options):
        owner = self
        class Response:
            async def ainvoke(self, messages):
                owner.calls.append((schema, options, json.loads(messages[-1][1])))
                if schema is ResearchPlan:
                    parsed = {'category':'Clinical logistics', 'jurisdiction':'India', 'missing_organization_identity':True,
                              'queries':[{'query':'clinical logistics India public guidance', 'purpose':'compliance'}]}
                    error = None
                else:
                    parsed = brief_for(cases()[0])
                    for item in parsed['fields']:
                        item['value'] = json.loads(item.pop('value_json'))
                    error = ValueError('fields.0.value: invalid typed value') if owner.invalid else None
                    owner.invalid = max(0, owner.invalid - 1)
                raw = SimpleNamespace(content='malformed draft' if error else json.dumps(parsed), tool_calls=[],
                                      usage_metadata={'input_tokens':11, 'output_tokens':7, 'total_tokens':18})
                return {'raw':raw, 'parsed':None if error else parsed, 'parsing_error':error}
        return Response()


class ResearchRecoveryTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='research-recovery-')
        self.addCleanup(self.temp.cleanup)
        env = patch.dict('os.environ', {'PROCUREMENT_QUOTE_DB':str(Path(self.temp.name)/'quotes.sqlite')})
        env.start(); self.addCleanup(env.stop)

    def test_native_values_validate_without_nested_json_and_legacy_errors_name_field(self):
        for kind, value in [('string','India'), ('integer',0), ('number',2.5), ('boolean',False), ('string_list',['A','B']), ('string',None)]:
            data = field('answer','Question',value,'evidence',kind=kind)
            data['value'] = value; data.pop('value_json')
            with self.subTest(kind=kind, value=value):
                self.assertEqual(RequirementField.model_validate(data).value, value)
        schema = RequirementField.model_json_schema()
        self.assertIn('value',schema['required']); self.assertNotIn('value_json',schema['properties'])
        bad = field('country','Country','India','India'); bad['value_json'] = 'India'
        with self.assertRaisesRegex(ValueError,'Field country: invalid legacy'):
            RequirementField.model_validate(bad)
        for kind,value in [('integer',True),('integer',1.5),('boolean','false'),('number',float('inf'))]:
            bad = field('answer','Question',kind=kind); bad.pop('value_json'); bad.update(value=value,origin='request')
            with self.assertRaises(ValueError): RequirementField.model_validate(bad)

    async def test_repair_reuses_research_keeps_missing_answers_and_captures_failed_usage(self):
        model, search = StructuredDouble(), SearchDouble()
        agent = ProcurementRequirementsResearcher(StructuredResearchModel(), search)
        class Hub:
            async def invoke(self, *_): return await agent.run({'request':cases()[0][0], 'context':{}})
        with patch('procurement_poc.model_runtime.configured_model', return_value=model):
            response = await invoke_with_model_config(Hub(),'research',{},'','',{'provider':'openai','model':'test'})
        result, spans = response['__agent_result__'], response['__agent_observability__']['model_calls']
        self.assertEqual(len(search.queries),1); self.assertEqual(len(model.calls),3)
        self.assertEqual(len(spans),3); self.assertEqual(len({s['call_id'] for s in spans}),3)
        self.assertEqual([s['status'] for s in spans],['completed','failed','completed'])
        self.assertEqual(spans[1]['response']['content'],'malformed draft')
        self.assertEqual(sum(s['usage']['total_tokens'] for s in spans),54)
        self.assertEqual(model.calls[2][2]['evidence'],model.calls[1][2]['evidence'])
        self.assertIn('fields.0.value',model.calls[2][2]['validation_feedback'])
        self.assertTrue(all(opts == {'include_raw':True,'method':'json_schema','strict':True} for _,opts,_ in model.calls))
        wire = model.calls[1][0]
        self.assertIsInstance(wire, dict)
        self.assertEqual(wire['properties']['obligations']['items']['properties']['source_ids']['items']['enum'], ['web_test'])
        self.assertEqual(model.calls[1][2]['available_source_ids'], ['web_test'])
        self.assertEqual(set(result['missing_requirements']),{'temperature','sites','sample_types','volume','term'})
        self.assertEqual(result['proposed_requirements']['specifications']['certification'],'GDP')
        self.assertIsNone(_invocation_config.get()); self.assertIsNone(_invocation_model_calls.get())

    async def test_exhausted_repair_pauses_restores_and_requires_approval_before_retry(self):
        model,search = StructuredDouble(invalid=2), SearchDouble()
        hub=build_demo_hub(); agent=ProcurementRequirementsResearcher(StructuredResearchModel(),search)
        key='procurement_requirements_researcher'
        hub._registrations[key]=replace(hub._registrations[key],runtime=agent)
        planner=_ModelDouble([generic_plan(),generic_plan()], [OutcomeAssessment(decision='complete',reason='Premature model claim')]*3)
        graph=_Harness(hub,planner,self.temp.name)
        store=WorkflowTraceStore(Path(self.temp.name)/'trace.sqlite')
        async def collect(stream):
            events=[event async for event in stream]
            for event in events: store.record_event(event,'test-conversation')
            return _result(events),events
        with patch('procurement_poc.model_runtime.configured_model',return_value=model):
            first,_=await collect(graph.stream(cases()[0][0],run_id='repair'))
            self.assertEqual(first['status'],'awaiting_plan_approval'); self.assertEqual(search.queries,[])
            paused,events=await collect(graph.stream_resume('repair',True))
            self.assertEqual(paused['status'],'awaiting_clarification')
            self.assertEqual(paused['approval']['origin'],'agent_failure'); self.assertTrue(paused['approval']['can_retry_agent'])
            self.assertEqual(paused['approval']['input_revision_options'],[])
            self.assertEqual(len(search.queries),1); self.assertEqual(len(planner.plans),1)
            failures=[e for e in events if e.get('event')=='agent_model_failed']
            self.assertEqual(len(failures),2); self.assertEqual(failures[0]['response']['content'],'malformed draft')
            self.assertEqual(failures[0]['usage']['total_tokens'],18)
            self.assertEqual(store.get_run_snapshot('repair')['result']['approval']['origin'],'agent_failure')
            graph=_Harness(hub,planner,self.temp.name)
            retry,_=await collect(graph.stream_resume('repair',{'approved':True,'retry_agent':True}))
            self.assertEqual(retry['status'],'awaiting_plan_approval'); self.assertEqual(len(search.queries),1)
            form,_=await collect(graph.stream_resume('repair',True))
            self.assertEqual(form['approval']['input_key'],'procurement_brief')
            self.assertEqual(form['approval']['proposed_value']['specifications']['replacement'],'< 24-hour excursion replacement')
            self.assertEqual(len(search.queries),2)
            self.assertNotIn('suppliers',form['outputs']); self.assertNotIn('dispatch',form['outputs'])
        self.assertIsNone(_invocation_config.get()); self.assertIsNone(_invocation_model_calls.get())

    async def test_citation_only_compliance_remains_unresolved_and_cannot_reach_rfp_approval(self):
        case=cases()[0]; brief=brief_for(case); research=deepcopy(RESEARCH)
        research[0]['sources'][0]['excerpt']=''
        research[0]['research_summary']='A generated summary claims everything is current.'
        proposal=compile_brief(case[0],{},ProcurementBrief.model_validate(brief),research)
        self.assertEqual(proposal['compliance_requirements'][0]['verification'],'needs_review')
        self.assertIn('citations only',' '.join(proposal['limitations']))
        class CitationsOnly:
            async def search(self,query): return research[0]
        inputs={'request':case[0],'brief':proposal['proposed_requirements'],
                'recipients':[{'vendor_id':'test','name':'Test','email':'q@example.org'}]}
        # An old saved "sourced" flag also cannot bypass the missing text.
        inputs['brief']['compliance_requirements'][0]['verification']='sourced_requirement'
        result=(await ProcurementRFPAuthor(ModelDouble(brief),CitationsOnly()).run(inputs))['__agent_result__']
        self.assertEqual(result['status'],'blocked_pending_evidence'); self.assertFalse(result['requires_buyer_approval'])
        self.assertEqual(result['selected_suppliers'],[])

    async def test_failed_call_collection_is_isolated_between_concurrent_invocations(self):
        class Hub:
            async def invoke(self,agent,inputs):
                with observed_model_call('test',agent,'draft',[]) as span:
                    span['usage']={'input_tokens':2,'output_tokens':1,'total_tokens':3}
                    await asyncio.sleep(0)
                    if agent=='failed': raise ResearchOutputError('Malformed answer')
                return {'value':agent}
        failed,success=await asyncio.gather(*(invoke_with_model_config(Hub(),agent,{},'','',{})
                                            for agent in ['failed','success']),return_exceptions=True)
        self.assertIsInstance(failed,ResearchOutputError)
        self.assertEqual([s['model'] for s in failed.agent_model_calls],['failed'])
        self.assertEqual([s['model'] for s in success['__agent_observability__']['model_calls']],['success'])
        self.assertEqual(failed.agent_model_calls[0]['status'],'failed')
        self.assertIsNone(_invocation_config.get()); self.assertIsNone(_invocation_model_calls.get())

    def test_intermediate_failures_do_not_mark_recovering_run_terminally_failed(self):
        store=WorkflowTraceStore(Path(self.temp.name)/'status.sqlite')
        def event(name,**extra):
            return store.record_event({'kind':'trace_event','event':name,'run_id':'status',**extra},'conversation')
        event('workflow_started')
        for name in ['agent_model_failed','tool_failed','agent_failed']:
            event(name)
            self.assertEqual(store.get_run_snapshot('status')['run']['status'],'running')
        event('workflow_node_failed',retryable_nodes=['plan'])
        self.assertEqual(store.get_run_snapshot('status')['run']['status'],'failed')
        self.assertTrue(store.get_run_snapshot('status')['retryable'])

    def test_repeated_failure_requires_distinct_generations_and_excludes_unsafe_actions(self):
        graph=_Harness(build_demo_hub(),_ModelDouble([]),self.temp.name)
        failure={'__execution_status__':'failed','error_type':'ValueError','failure_fingerprint':'same'}
        step={'step_id':'one','agent':{'retry_safe':True}}
        event={'step':'one','status':'failed','error_type':'ValueError','failure_fingerprint':'same','step_generation':0}
        state={'approved_plan':[step],'outputs':{'one':{'result':failure}},'completed_steps':['one'],
               'completed_generations':{'one':0},'events':[event,dict(event)]}
        self.assertEqual(graph._buyer_retry_step_ids(state),[])
        state['events'].append({**event,'step_generation':1})
        self.assertEqual(graph._buyer_retry_step_ids(state),['one'])
        step['agent']['retry_safe']=False
        self.assertEqual(graph._buyer_retry_step_ids(state),[])
