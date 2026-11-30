"""Generic research contracts and real graph gates, with deterministic model/search doubles."""
from __future__ import annotations

import asyncio
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from procurement_poc.dynamic_graph import OutcomeAssessment
from procurement_poc.model_runtime import invoke_with_model_config, _invocation_config
from procurement_poc.procurement_research import ProcurementRequirementsResearcher, ProcurementSupplierResearcher, ProcurementRFPAuthor
from procurement_poc.registry import build_demo_hub
from procurement_poc.research_contracts import ProcurementBrief, ResearchPlan, compile_brief
from procurement_poc.workflow.validation import WorkflowValidation
from procurement_poc.demo_recipients import demo_recipient
from support.workflow import _Harness, _ModelDouble, _result

from support.research import RESEARCH, SearchDouble, ModelDouble, cases, brief_for, generic_plan


class GenericProcurementTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='generic-procurement-');self.addCleanup(self.temp.cleanup)
        env=patch.dict('os.environ', {'PROCUREMENT_QUOTE_DB':str(Path(self.temp.name)/'quotes.sqlite')})
        env.start();self.addCleanup(env.stop)

    async def collect(self,stream): return _result([e async for e in stream])

    def hub(self,model,search):
        hub=build_demo_hub()
        for key,cls in [('procurement_requirements_researcher',ProcurementRequirementsResearcher),('procurement_supplier_researcher',ProcurementSupplierResearcher),('procurement_rfp_author',ProcurementRFPAuthor)]:
            hub._registrations[key]=replace(hub._registrations[key],runtime=cls(model,search))
        calls=[];invoke=hub.invoke_versioned
        async def record(agent,*args):
            calls.append(agent);return await invoke(agent,*args)
        hub.invoke_versioned=record
        return hub,calls

    async def test_four_categories_use_same_graph_and_confirmed_values_reach_exact_approved_dispatch(self):
        for index,case in enumerate(cases()):
            with self.subTest(category=case[1]):
                brief=brief_for(case); research_model=ModelDouble(brief); search=SearchDouble();hub,calls=self.hub(research_model,search)
                planner=_ModelDouble([generic_plan()],[OutcomeAssessment(decision='complete',reason='Premature model completion') for _ in range(10)])
                graph=_Harness(hub,planner,self.temp.name);run=f'generic-{index}'
                initial=await self.collect(graph.stream(case[0],run_id=run))
                self.assertEqual(initial['status'],'awaiting_plan_approval');self.assertEqual(calls,[])
                form=await self.collect(graph.stream_resume(run,True))
                self.assertEqual(form['approval']['input_key'],'procurement_brief')
                value=deepcopy(form['approval']['proposed_value']);value['specifications'].update(case[3])
                self.assertNotIn('ram_gb',value['specifications'])
                recipients=await self.collect(graph.stream_resume(run,{'approved':True,'context_patch':{'procurement_brief':value}}))
                self.assertEqual(recipients['approval']['input_key'],'procurement_recipients')
                selected=recipients['approval']['proposed_value']
                self.assertTrue(all(r['email'].endswith('@suppliers.example.test') for r in selected))
                graph=_Harness(hub,planner,self.temp.name) # restore the persisted input gate
                rfp=await self.collect(graph.stream_resume(run,{'approved':True,'context_patch':{'procurement_recipients':selected}}))
                self.assertEqual(rfp['status'],'awaiting_agent_approval')
                self.assertEqual(rfp['approval']['step_id'],'rfp')
                self.assertEqual(rfp['approval']['result']['document']['confirmed_requirements'],value)
                self.assertEqual(rfp['approval']['result']['invitation_shortlist'],selected)
                self.assertNotIn('procurement_rfp_distribution',calls)
                final=await self.collect(graph.stream_resume(run,True))
                self.assertEqual(final['status'],'completed');self.assertEqual(final['run_id'],run)
                self.assertEqual(final['outputs']['dispatch']['result']['supplier_count'],len(selected))
                self.assertIn('simulated',final['answer']);self.assertIn('No email',final['answer'])
                self.assertIn('Final invitation shortlist',final['answer'])
                self.assertEqual(calls.count('procurement_rfp_distribution'),1)
                self.assertTrue(all(name.startswith('procurement_') for name in calls))

    async def test_dynamic_fields_preserve_given_answers_and_missing_values_are_not_defaulted(self):
        for case in cases():
            brief=brief_for(case)
            result=(await ProcurementRequirementsResearcher(ModelDouble(brief),SearchDouble()).run({'request':case[0],'context':{}}))['__agent_result__']
            self.assertEqual(set(result['missing_requirements']),set(case[3]))
            for f in case[2]:
                if f['origin']=='request': self.assertEqual(result['proposed_requirements']['specifications'][f['field_id']],json.loads(f['value_json']))
            confirmed=deepcopy(result['proposed_requirements']);confirmed['specifications'].update(case[3])
            WorkflowValidation._validate_json_schema_value(confirmed,result['confirmation_schema'],'brief')
            confirmed['compliance_requirements']=[]
            with self.assertRaises(ValueError): WorkflowValidation._validate_json_schema_value(confirmed,result['confirmation_schema'],'brief')

    async def test_recorded_eight_blank_contacts_can_select_two_and_complete_demo_distribution(self):
        recorded=json.loads((Path(__file__).parent/'fixtures/trace_e1ae4b39.json').read_text())
        gate=recorded['recipient_gate'];candidate_fields=('name','website_source_id','email','email_source_id','relevance','unverified_requirements')
        suppliers={'candidates':[{key:candidate[key] for key in candidate_fields} for candidate in gate['result']['candidates']],'limitations':[]}
        class RecordedSearch(SearchDouble):
            async def search(self,query):
                result=await super().search(query)
                result['sources'].extend({**source,'excerpt':''} for source in gate['result']['research_sources'])
                return result
        case=cases()[0];model=ModelDouble(brief_for(case),suppliers=suppliers);hub,calls=self.hub(model,RecordedSearch())
        planner=_ModelDouble([generic_plan()],[OutcomeAssessment(decision='complete',reason='Premature') for _ in range(12)])
        graph=_Harness(hub,planner,self.temp.name);run='recorded-demo-recipients'
        await self.collect(graph.stream(case[0],run_id=run));form=await self.collect(graph.stream_resume(run,True))
        values=form['approval']['proposed_value'];values['specifications'].update(case[3])
        review=await self.collect(graph.stream_resume(run,{'approved':True,'context_patch':{'procurement_brief':values}}))
        self.assertEqual(len(review['approval']['result']['candidates']),8)
        self.assertEqual(review['approval']['proposed_value'],[]) # citation-only leads need deliberate selection
        self.assertEqual(review['approval']['result']['missing_requirements'],[])
        self.assertTrue(all(c['email'] is None for c in review['approval']['result']['candidates']))
        selected=[demo_recipient(r) for r in review['approval']['result']['candidates'] if r['vendor_id'] in recorded['selected_vendor_ids']]
        graph=_Harness(hub,planner,self.temp.name)
        empty=await self.collect(graph.stream_resume(run,{'approved':True,'context_patch':{'procurement_recipients':[]}}))
        self.assertEqual(empty['status'],'awaiting_external_input');self.assertNotIn('procurement_rfp_author',calls)
        rfp=await self.collect(graph.stream_resume(run,{'approved':True,'context_patch':{'procurement_recipients':selected}}))
        self.assertEqual(rfp['status'],'awaiting_agent_approval');self.assertEqual(rfp['approval']['result']['invitation_shortlist'],selected)
        self.assertEqual([r['name'] for r in selected],['Akuratemp','ColdBox'])
        self.assertNotIn('procurement_rfp_distribution',calls)
        final=await self.collect(graph.stream_resume(run,True));receipt=final['outputs']['dispatch']['result']
        self.assertEqual(final['status'],'completed');self.assertEqual(receipt['supplier_count'],2)
        self.assertEqual(receipt['dispatch_status'],'simulated_not_sent')
        self.assertEqual({(r['vendor_id'],r['email']) for r in receipt['recipient_results']},{(r['vendor_id'],r['email']) for r in selected})
        self.assertEqual(calls.count('procurement_rfp_distribution'),1)
        self.assertIn('supplier qualification remains pending',final['answer'])

    async def test_company_clarification_survives_planning_and_reaches_research(self):
        case=cases()[2];brief=brief_for(case)
        brief['fields'][0].update(value_json='"Test Company campus A"',origin='context',provided_evidence='Test Company campus A')
        model=ModelDouble(brief,missing_identity=False);hub,calls=self.hub(model,SearchDouble())
        question=generic_plan().model_copy(update={'steps':[],'clarification_question':'Which organization and campus is this?'})
        planner=_ModelDouble([question,generic_plan()])
        graph=_Harness(hub,planner,self.temp.name)
        initial=await self.collect(graph.stream(case[0],run_id='identity'))
        self.assertEqual(initial['status'],'awaiting_clarification');self.assertEqual(calls,[])
        planned=await self.collect(graph.stream_resume('identity',{'approved':True,'clarification_response':'Test Company campus A'}))
        self.assertEqual(planned['status'],'awaiting_plan_approval')
        form=await self.collect(graph.stream_resume('identity',True))
        self.assertEqual(form['approval']['proposed_value']['specifications']['organization'],'Test Company campus A')
        query_payload=next(p for s,p in model.calls if s is ResearchPlan)
        self.assertEqual(query_payload['buyer_clarifications'][0]['answer'],'Test Company campus A')

    async def test_unresolved_rfp_and_buyer_decline_never_distribute(self):
        for blocked in (True,False):
            case=cases()[1];brief=brief_for(case);model=ModelDouble(brief)
            if blocked:
                model.draft={'title':'RFP','sections':[{'title':'Scope','text':'Requirements'}],'obligations':brief['obligations'],
                    'unresolved_issues':['Confirm current certificate applicability'], 'compliance_research_complete':False,'compliance_assessment':'Needs authoritative evidence.'}
            hub,calls=self.hub(model,SearchDouble())
            planner=_ModelDouble([generic_plan()],[OutcomeAssessment(decision='complete',reason='Premature') for _ in range(10)])
            graph=_Harness(hub,planner,self.temp.name);run=f'blocked-{blocked}'
            await self.collect(graph.stream(case[0],run_id=run))
            form=await self.collect(graph.stream_resume(run,True))
            values=form['approval']['proposed_value'];values['specifications'].update(case[3])
            recipients=await self.collect(graph.stream_resume(run,{'approved':True,'context_patch':{'procurement_brief':values}}))
            rfp=await self.collect(graph.stream_resume(run,{'approved':True,'context_patch':{'procurement_recipients':recipients['approval']['proposed_value']}}))
            self.assertEqual(rfp['status'],'awaiting_clarification' if blocked else 'awaiting_agent_approval')
            if blocked: self.assertFalse(rfp['outputs']['rfp']['result']['requires_buyer_approval'])
            stopped=await self.collect(graph.stream_resume(run,False))
            self.assertEqual(stopped['status'],'cancelled');self.assertNotIn('procurement_rfp_distribution',calls)

    async def test_public_assets_require_identity_and_inventory_options_require_real_inventory(self):
        case=cases()[2];brief=brief_for(case);area=brief['fields'][1]
        area.update(value_json='"100000 square metres"',origin='web',source_ids=['web_test'])
        with self.assertRaisesRegex(ValueError,'organization and site identity'):
            await ProcurementRequirementsResearcher(ModelDouble(brief),SearchDouble()).run({'request':case[0],'context':{}})
        brief=brief_for(cases()[1]);brief['fields'][2]['options']=[{'value':'Private warehouse X','basis':'organization_inventory','source_ids':[]}]
        compiled=compile_brief(cases()[1][0],{},ProcurementBrief.model_validate(brief),RESEARCH)
        self.assertNotIn('x-options',compiled['confirmation_schema']['properties']['specifications']['properties']['warehouses']['items'])
        self.assertIn('warehouses',compiled['missing_requirements'])
        self.assertTrue(any('Unverified inventory suggestions were omitted' in note for note in compiled['limitations']))
        model=ModelDouble(brief)
        result=await ProcurementRequirementsResearcher(model,SearchDouble()).run({'request':cases()[1][0],'context':{'organization_assets':[{'name':'Private warehouse X','country':'India'}]}})
        self.assertEqual(len(result['__agent_result__']['confirmation_schema']['properties']['specifications']['properties']['warehouses']['items']['x-options']),1)
        plan_payload=next(p for s,p in model.calls if s is ResearchPlan)
        self.assertNotIn('organization_assets',plan_payload['context'])

    async def test_inventory_suggestions_require_exact_asset_names_or_ids_without_guessing_basis(self):
        case=cases()[1];brief=brief_for(case)
        brief['fields'][2]['options']=[{'value':value,'basis':'organization_inventory','source_ids':[]}
            for value in ['Private warehouse X','WH-1','warehouse','India','4','Recycled kraft']]
        context={'organization_assets':[{'id':'WH-1','name':'Private warehouse X','country':'India','printing_colors':4}]}
        compiled=compile_brief(case[0],context,ProcurementBrief.model_validate(brief),RESEARCH)
        schema=compiled['confirmation_schema']['properties']['specifications']['properties']['warehouses']['items']
        self.assertEqual([o['value'] for o in schema['x-options']],['Private warehouse X','WH-1'])
        self.assertTrue(all(o['basis']=='organization_inventory' for o in schema['x-options']))
        self.assertNotIn('warehouses',compiled['proposed_requirements']['specifications'])
        self.assertEqual(sum('Unverified inventory' in note for note in compiled['limitations']),1)

    async def test_recorded_boolean_options_do_not_require_private_inventory(self):
        recorded=json.loads((Path(__file__).parent/'fixtures/trace_207f5589.json').read_text())
        case=cases()[1];brief=brief_for(case)
        field=deepcopy(recorded['field']);field['source_ids']=['web_test']
        for option in field['options']: option['source_ids']=['web_test']
        brief['fields'].append(field)
        model=ModelDouble(brief)
        result=(await ProcurementRequirementsResearcher(model,SearchDouble()).run({'request':case[0],'context':{}}))['__agent_result__']
        schema=result['confirmation_schema']['properties']['specifications']['properties']['fsc_certification_required']
        self.assertEqual(schema['type'],'boolean')
        self.assertEqual(schema['x-source-ids'],['web_test'])
        self.assertNotIn('x-options',schema)
        self.assertIs(result['proposed_requirements']['specifications']['fsc_certification_required'],True)
        self.assertEqual(set(result['missing_requirements']),{'sizes','warehouses'})
        self.assertEqual(sum(issubclass(s,ProcurementBrief) for s,p in model.calls),1)
        # An unanswered boolean still needs confirmation; discarded suggestions cannot supply it.
        field.update(value=None,origin='missing',provided_evidence='')
        compiled=compile_brief(case[0],{},ProcurementBrief.model_validate(brief),RESEARCH)
        self.assertIn('fsc_certification_required',compiled['missing_requirements'])
        self.assertNotIn('fsc_certification_required',compiled['proposed_requirements']['specifications'])
        # Actual field evidence still must validate, even though redundant options are ignored.
        field['source_ids']=['invented']
        with self.assertRaises(ValueError):
            compile_brief(case[0],{},ProcurementBrief.model_validate(brief),RESEARCH)

    async def test_recorded_boolean_field_survives_restored_gates_and_demo_dispatch(self):
        recorded=json.loads((Path(__file__).parent/'fixtures/trace_207f5589.json').read_text())
        case=cases()[1];brief=brief_for(case)
        field=deepcopy(recorded['field']);field['source_ids']=['web_test'];brief['fields'].append(field)
        for option in field['options']: option['source_ids']=['web_test']
        model=ModelDouble(brief);hub,calls=self.hub(model,SearchDouble())
        planner=_ModelDouble([generic_plan()],[OutcomeAssessment(decision='complete',reason='Premature') for _ in range(10)])
        graph=_Harness(hub,planner,self.temp.name);run='recorded-boolean-options'
        initial=await self.collect(graph.stream(case[0],run_id=run))
        self.assertEqual(initial['status'],'awaiting_plan_approval');self.assertEqual(calls,[])
        form=await self.collect(graph.stream_resume(run,True))
        self.assertEqual(form['approval']['input_key'],'procurement_brief')
        value=deepcopy(form['approval']['proposed_value']);value['specifications'].update(case[3])
        graph=_Harness(hub,planner,self.temp.name)
        recipients=await self.collect(graph.stream_resume(run,{'approved':True,'context_patch':{'procurement_brief':value}}))
        selected=recipients['approval']['proposed_value']
        rfp=await self.collect(graph.stream_resume(run,{'approved':True,'context_patch':{'procurement_recipients':selected}}))
        self.assertEqual(rfp['status'],'awaiting_agent_approval')
        self.assertIs(rfp['approval']['result']['document']['confirmed_requirements']['specifications']['fsc_certification_required'],True)
        self.assertNotIn('procurement_rfp_distribution',calls)
        graph=_Harness(hub,planner,self.temp.name)
        final=await self.collect(graph.stream_resume(run,True))
        self.assertEqual(final['status'],'completed')
        self.assertEqual(final['outputs']['dispatch']['result']['dispatch_status'],'simulated_not_sent')
        self.assertEqual(calls.count('procurement_rfp_distribution'),1)

    async def test_fabricated_citations_defaults_and_request_evidence_are_rejected(self):
        case=cases()[0]
        for mutate in [lambda b:b['fields'][0].update(value_json='"2-8C"'),lambda b:b['fields'][2].update(provided_evidence='not in request'),lambda b:b['obligations'][0].update(source_ids=['invented'])]:
            brief=brief_for(case);mutate(brief)
            with self.assertRaises(ValueError): compile_brief(case[0],{},ProcurementBrief.model_validate(brief),RESEARCH)

    async def test_unproven_contacts_stay_unknown_while_demo_emails_are_automatic(self):
        case=cases()[0];model=ModelDouble(brief_for(case));model.suppliers={'candidates':[{'name':'Supplier','website_source_id':'web_test','email':'invented@example.org','email_source_id':'web_test','relevance':'Candidate','unverified_requirements':['All certifications']}],'limitations':[]}
        model.suppliers['candidates'][0].update(service_role='primary_provider', service_role_reason='Synthetic service evidence',
                                              service_role_evidence='Provides the complete requested service.')
        agent=ProcurementSupplierResearcher(model,SearchDouble())
        result=(await agent.run({'request':case[0],'brief':{}}))['__agent_result__']
        self.assertEqual(result['proposed_recipients'][0],demo_recipient(result['candidates'][0]))
        self.assertEqual(result['missing_requirements'],[])
        self.assertIsNone(result['candidates'][0]['email']);self.assertEqual(result['candidates'][0]['qualification_status'],'not_verified')
        model.suppliers['candidates'][0]['email_source_id']=None
        result=(await agent.run({'request':case[0],'brief':{}}))['__agent_result__']
        self.assertEqual(result['proposed_recipients'][0],demo_recipient(result['candidates'][0]))
        self.assertIsNone(result['candidates'][0]['email'])
        model.suppliers['candidates'][0].update(email='quotes@supplier.example.org',email_source_id='web_test')
        result=(await agent.run({'request':case[0],'brief':{}}))['__agent_result__']
        self.assertEqual(result['candidates'][0]['email'],'quotes@supplier.example.org')
        self.assertNotEqual(result['proposed_recipients'][0]['email'],result['candidates'][0]['email'])
        real_contact=deepcopy(result['proposed_recipients']);real_contact[0]['email']='quotes@supplier.example.org'
        with self.assertRaises(ValueError): WorkflowValidation._validate_json_schema_value(real_contact,result['confirmation_schema'],'recipients')
        model.suppliers['candidates'][0]['email_source_id']='unreturned_contact_source'
        result=(await agent.run({'request':case[0],'brief':{}}))['__agent_result__']
        self.assertIsNone(result['candidates'][0]['email']);self.assertIsNone(result['candidates'][0]['email_source_id'])
        self.assertEqual(result['missing_requirements'],[])
        model.suppliers={'candidates':[],'limitations':['No matching evidence.']}
        result=(await agent.run({'request':case[0],'brief':{}}))['__agent_result__']
        self.assertEqual(result['proposed_recipients'],[]);self.assertEqual(result['missing_requirements'],['invitation_recipients'])

    async def test_unresolved_prior_compliance_cannot_disappear_and_blocks_approval(self):
        case=cases()[2];brief=brief_for(case);brief['obligations'][0]['verification']='needs_review'
        proposed=compile_brief(case[0],{},ProcurementBrief.model_validate(brief),RESEARCH)['proposed_requirements']
        model=ModelDouble(brief);model.draft={'title':'RFP','sections':[{'title':'Scope','text':'Details'}],'obligations':[], 'unresolved_issues':[], 'compliance_research_complete':True,'compliance_assessment':'Everything is fine'}
        agent=ProcurementRFPAuthor(model,SearchDouble());inputs={'request':case[0],'brief':proposed,'recipients':[{'vendor_id':'x','name':'Test','email':'q@example.org'}]}
        blocked=(await agent.run(inputs))['__agent_result__']
        self.assertFalse(blocked['requires_buyer_approval'])
        self.assertEqual(blocked['__execution_status__'], 'failed')
        self.assertTrue(blocked['requires_buyer_retry'])
        self.assertIsNone(blocked['workflow_control'])
        self.assertEqual(blocked['selected_suppliers'],[])
        self.assertEqual(blocked['invitation_shortlist'],[demo_recipient(inputs['recipients'][0])])
        model.draft['obligations']=[{**brief['obligations'][0],'verification':'sourced_requirement','applicability':'Resolved by current source.'}]
        resolved=(await agent.run(inputs))['__agent_result__']
        self.assertTrue(resolved['requires_buyer_approval'])
        self.assertEqual(resolved['document']['mandatory_compliance_requirements'][0]['verification'],'sourced_requirement')
        original=deepcopy(brief['obligations'][0]);original['verification']='sourced_requirement'
        inputs['brief']['compliance_requirements']=[original]
        model.draft['obligations'][0]['applicability']='Model tries to replace a mandatory condition.'
        retained=(await agent.run(inputs))['__agent_result__']
        self.assertEqual(retained['document']['mandatory_compliance_requirements'],[original])

    async def test_search_outage_returns_no_guessed_requirements(self):
        class Offline:
            async def search(self,query): raise RuntimeError('Search unavailable')
        model=ModelDouble(brief_for(cases()[0]))
        with self.assertRaisesRegex(RuntimeError,'Search unavailable'):
            await ProcurementRequirementsResearcher(model,Offline()).run({'request':cases()[0][0],'context':{}})
        self.assertEqual([s for s,_ in model.calls],[ResearchPlan])

    async def test_pinned_agent_model_config_is_isolated_between_parallel_runs(self):
        class Hub:
            async def invoke(self,agent,inputs):
                await asyncio.sleep(0)
                return deepcopy(_invocation_config.get())
        one,two=await asyncio.gather(*(invoke_with_model_config(Hub(),'test',{},'','',{'model':name}) for name in ['first','second']))
        self.assertEqual(one['model'],'first');self.assertEqual(two['model'],'second');self.assertIsNone(_invocation_config.get())
