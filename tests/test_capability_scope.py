"""Recorded clinical request must never execute the laptop requirements fixture."""
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from procurement_poc.dynamic_graph import WorkflowPlan, OutcomeAssessment
from procurement_poc.procurement_research import ProcurementRequirementsResearcher, ProcurementSupplierResearcher, ProcurementRFPAuthor
from procurement_poc.registry import build_demo_hub
from support.research import cases, brief_for, ModelDouble, SearchDouble, generic_plan
from support.workflow import _Harness, _ModelDouble, _result

HARDWARE_AGENTS = {'sop_requirements_analyst','vendor_discovery_history_analyst','vendor_response_intake',
    'vendor_bid_extractor','vendor_quote_file_extractor','compliance_tco_evaluator','award_advisor',
    'rfp_policy_architect','supplier_outreach_coordinator'}


class CapabilityScopeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='capability-scope-'); self.addCleanup(self.temp.cleanup)
        env=patch.dict('os.environ', {'PROCUREMENT_QUOTE_DB':str(Path(self.temp.name)/'quotes.sqlite')})
        env.start(); self.addCleanup(env.stop)
        self.fixture=json.loads((Path(__file__).parent/'fixtures/trace_4ceb5766.json').read_text())
        self.bad=WorkflowPlan.model_validate(self.fixture['plan'])
        self.latest=json.loads((Path(__file__).parent/'fixtures/trace_324f3a67.json').read_text())

    def hub(self):
        hub=build_demo_hub(); model=ModelDouble(brief_for(cases()[0])); search=SearchDouble()
        for name,cls in [('procurement_requirements_researcher',ProcurementRequirementsResearcher),
                         ('procurement_supplier_researcher',ProcurementSupplierResearcher),('procurement_rfp_author',ProcurementRFPAuthor)]:
            hub._registrations[name]=replace(hub._registrations[name],runtime=cls(model,search))
        calls=[]; invoke=hub.invoke_versioned
        async def record(name,*args): calls.append(name); return await invoke(name,*args)
        hub.invoke_versioned=record
        return hub,calls

    async def test_recorded_wrong_plan_is_repaired_before_approval_and_clinical_form_finishes_correct_path(self):
        hub,calls=self.hub()
        planner=_ModelDouble([self.bad,generic_plan()],[OutcomeAssessment(decision='complete',reason='Check barriers') for _ in range(8)])
        graph=_Harness(hub,planner,self.temp.name)
        stale={'category':'IT Hardware','confirmed_requirements':{'category':'IT Hardware','minimum_ram_gb':32}}
        events=[e async for e in graph.stream(self.fixture['request'],context=stale,run_id='clinical',
            conversation_memory={'latest':{'request':'Source 500 developer laptops','answer':'A laptop shortlist was prepared.'},'previous':[]})]
        first=_result(events)
        self.assertEqual(first['status'],'awaiting_plan_approval'); self.assertEqual(calls,[])
        self.assertTrue(any(e.get('event')=='planner_repair_completed' for e in events))
        loaded=next(e for e in events if e.get('event')=='catalog_loaded')
        self.assertIn('sop_requirements_analyst',loaded['out_of_scope_agent_ids'])
        self.assertIn('vendor_discovery_history_analyst',loaded['out_of_scope_agent_ids'])
        self.assertEqual(set(loaded['out_of_scope_agent_ids']),HARDWARE_AGENTS)
        self.assertTrue(all(step['agent_id'].startswith('procurement_') for step in first['plan']))
        form=_result([e async for e in graph.stream_resume('clinical',True)])
        self.assertEqual(form['approval']['input_key'],'procurement_brief')
        fields=form['approval']['input_schema']['properties']['specifications']['properties']
        self.assertEqual(set(fields),{'temperature','sites','telemetry','certification','replacement','country','sample_types','volume','term','handling_notes'})
        value=deepcopy(form['approval']['proposed_value']); value['specifications'].update(cases()[0][3])
        self.assertEqual(value['specifications']['certification'],'GDP')
        graph=_Harness(hub,planner,self.temp.name)
        recipients=_result([e async for e in graph.stream_resume('clinical',{'approved':True,'context_patch':{'procurement_brief':value}})])
        rfp=_result([e async for e in graph.stream_resume('clinical',{'approved':True,'context_patch':{'procurement_recipients':recipients['approval']['proposed_value']}})])
        self.assertEqual(rfp['status'],'awaiting_agent_approval')
        self.assertEqual(rfp['approval']['result']['document']['confirmed_requirements'],value)
        self.assertNotIn('procurement_rfp_distribution',calls)
        final=_result([e async for e in graph.stream_resume('clinical',True)])
        self.assertEqual(final['status'],'completed'); self.assertIn('simulated',final['answer'])
        self.assertEqual(calls.count('procurement_rfp_distribution'),1)
        self.assertTrue(all(name.startswith('procurement_') for name in calls))

    async def test_repeated_out_of_scope_plan_never_reaches_approval_or_fixture_execution(self):
        hub,calls=self.hub(); planner=_ModelDouble([self.bad,self.bad]); graph=_Harness(hub,planner,self.temp.name)
        result=_result([e async for e in graph.stream(self.fixture['request'],run_id='bad-scope')])
        self.assertEqual(result['status'],'awaiting_clarification')
        self.assertEqual(result['approval']['origin'],'planner_validation')
        self.assertEqual(result['plan'],[]); self.assertEqual(calls,[])
        stopped=_result([e async for e in graph.stream_resume('bad-scope',False)])
        self.assertEqual(stopped['status'],'cancelled'); self.assertEqual(calls,[])

    async def test_scope_is_enforced_at_validation_and_tool_boundary_despite_stale_hardware_context(self):
        hub,calls=self.hub(); graph=_Harness(hub,_ModelDouble([]),self.temp.name)
        catalog=await hub.catalog()
        # Even a planner-authored laptop literal cannot change the authoritative request scope.
        bad=self.bad.model_copy(deep=True)
        bad.steps[0].inputs[0].literal_value='Source 500 developer laptops'
        with self.assertRaisesRegex(ValueError,'outside the current request scope'):
            graph._validate_plan(bad.steps,catalog,request=self.fixture['request'])
        step=graph._validate_plan([bad.steps[0]],catalog,request='Source 500 developer laptops')[0]
        task={'step':step,'request':self.fixture['request'],'run_id':'scope-dispatch',
              'inputs':{'request':'Source 500 developer laptops','context':{}},
              'workspace_allowed_agent_ids':['sop_requirements_analyst'],
              'workspace_allowed_tool_ids':['sop.requirements.extract']}
        with patch('procurement_poc.workflow.worker.get_stream_writer',return_value=lambda _:None):
            failed=await graph._execute_agent(task)
        self.assertEqual(failed['outputs'][step['step_id']]['result']['__execution_status__'],'failed')
        self.assertEqual(calls,[])
        for case in cases():
            with self.subTest(category=case[1]), self.assertRaisesRegex(ValueError,'outside the current request scope'):
                await hub.invoke('sop_requirements_analyst',{'request':case[0],'context':{'category':'IT Hardware'}})
        actual=await hub.invoke('sop_requirements_analyst',{'request':'Source 500 developer laptops','context':{}})
        self.assertIn('minimum_ram_gb',actual['confirmation_schema']['properties'])

    async def test_all_recorded_mixed_drafts_are_rejected_before_approval(self):
        for index,draft in enumerate(self.latest['plans']):
            with self.subTest(draft=index):
                hub,calls=self.hub(); bad=WorkflowPlan.model_validate(draft)
                planner=_ModelDouble([bad,generic_plan()]);graph=_Harness(hub,planner,self.temp.name)
                events=[e async for e in graph.stream(self.latest['request'],run_id=f'mixed-{index}')]
                result=_result(events)
                self.assertEqual(result['status'],'awaiting_plan_approval');self.assertEqual(calls,[])
                self.assertEqual([step['agent_id'] for step in result['plan']],
                    ['procurement_requirements_researcher','procurement_supplier_researcher','procurement_rfp_author','procurement_rfp_distribution'])
                retry=next(e for e in events if e.get('event')=='planner_validation_retry')
                self.assertIn('unavailable agent',retry['error_message'])
                # Actual serialized payload, not just a UI label, must exclude the whole fixture chain.
                payload=json.loads(planner.calls[0][1][-1][1])
                allowed={agent['agent_id'] for agent in payload['available_agents']}
                self.assertFalse(HARDWARE_AGENTS & allowed)
                self.assertEqual(payload['required_completion'][0]['agent_ids'],['procurement_rfp_distribution'])
                self.assertEqual(payload['required_completion'][0]['agent_id'],'procurement_rfp_distribution')

    async def test_saved_failed_initial_plan_retries_with_current_catalog_and_preserves_approval(self):
        hub,calls=self.hub()
        # Recreate the previous build's partial scope coverage in isolated storage.
        previous=dict(hub._registrations)
        for name in HARDWARE_AGENTS - {'sop_requirements_analyst','vendor_discovery_history_analyst'}:
            reg=hub._registrations[name]
            hub._registrations[name]=replace(reg,spec=replace(reg.spec,
                input_schema={key:value for key,value in reg.spec.input_schema.items() if key!='x-request-scope'}))
        planner=_ModelDouble([WorkflowPlan.model_validate(p) for p in self.latest['plans'][:2]]+[generic_plan()])
        graph=_Harness(hub,planner,self.temp.name)
        paused=_result([e async for e in graph.stream(self.latest['request'],run_id='saved-failure')])
        self.assertEqual(paused['status'],'awaiting_clarification')
        self.assertEqual(paused['approval']['origin'],'planner_validation');self.assertEqual(calls,[])
        hub._registrations=previous
        graph=_Harness(hub,planner,self.temp.name)
        resumed=[e async for e in graph.stream_resume('saved-failure',{'approved':True,'retry_planner':True})]
        result=_result(resumed)
        self.assertEqual(result['run_id'],'saved-failure');self.assertEqual(result['status'],'awaiting_plan_approval')
        self.assertEqual(calls,[])
        self.assertTrue(any(e.get('event')=='planner_retry_reclassified' for e in resumed))
        payload=json.loads(planner.calls[-1][1][-1][1])
        self.assertEqual(payload['requirement'],self.latest['request'])
        self.assertFalse(HARDWARE_AGENTS & {agent['agent_id'] for agent in payload['available_agents']})
        self.assertEqual(payload['required_completion'][0]['agent_ids'],['procurement_rfp_distribution'])
        form=_result([e async for e in graph.stream_resume('saved-failure',True)])
        self.assertEqual(form['approval']['input_key'],'procurement_brief')
        self.assertEqual(calls,['procurement_requirements_researcher'])

    async def test_scope_filter_keeps_criteria_and_explicit_missing_capability_gaps(self):
        hub,_=self.hub();catalog=await hub.catalog();graph=_Harness(hub,_ModelDouble([]),self.temp.name)
        for case in cases():
            rules=graph._request_completion_requirements({'request':case[0]},catalog)
            self.assertEqual(rules[0]['agent_ids'],['procurement_rfp_distribution'])
            rules[0]['criterion']='Pinned buyer-approved endpoint criterion'
            projected=graph._request_completion_requirements({'request':case[0],'completion_requirements':rules},catalog)
            self.assertEqual(projected[0]['criterion'],rules[0]['criterion'])
            without_generic=tuple(agent for agent in catalog if not agent.agent_id.startswith('procurement_'))
            gap=graph._completion_capability_gap(projected,without_generic,{agent.agent_id:agent for agent in catalog})
            self.assertIn('Approved Procurement RFP Distribution',gap)
        laptop=graph._request_completion_requirements({'request':'Source 500 developer laptops'},catalog)
        self.assertEqual(laptop[0]['agent_ids'],['supplier_outreach_coordinator','procurement_rfp_distribution'])
