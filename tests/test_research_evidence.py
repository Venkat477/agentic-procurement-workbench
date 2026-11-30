"""Recorded RFP source-refresh regression; source availability is not supplier compliance."""
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from procurement_poc.procurement_research import ProcurementRFPAuthor, ProcurementRequirementsResearcher, ProcurementSupplierResearcher
from procurement_poc.research_contracts import source_catalog, compile_brief, ProcurementBrief, ResearchedRFP
from procurement_poc.registry import build_demo_hub
from support.research import ModelDouble, SearchDouble, cases, brief_for, RESEARCH, generic_plan
from support.workflow import _Harness, _ModelDouble, _result, OutcomeAssessment


def recorded():
    return json.loads((Path(__file__).parent/'fixtures/trace_50b9cb8c.json').read_text())


class SnapshotSearch:
    def __init__(self, research): self.research=research
    async def search(self, query): return deepcopy(self.research[0])


class RepairingRecordedDraft(ModelDouble):
    """Keep the original recorded draft; respond to a requested wording repair."""
    async def call(self, schema, instruction, payload, spans):
        value = await super().call(schema, instruction, payload, spans)
        if schema is ResearchedRFP and 'confirmed boundary' in payload.get('validation_feedback', ''):
            for section in value.sections:
                section.text = section.text.replace('within 24 hours', 'less than 24 hours')
        return value


class ResearchEvidenceTests(unittest.IsolatedAsyncioTestCase):
    async def test_recorded_complete_rfp_keeps_prior_text_and_reaches_buyer_review(self):
        fixture=recorded();original=deepcopy(fixture)
        agent=ProcurementRFPAuthor(RepairingRecordedDraft(brief_for(cases()[0]),draft=fixture['draft']),SnapshotSearch(fixture['research']))
        result=(await agent.run(fixture['inputs']))['__agent_result__']
        self.assertTrue(result['requires_buyer_approval'])
        self.assertIsNone(result['workflow_control'])
        self.assertEqual(len(result['document']['mandatory_compliance_requirements']),6)
        self.assertEqual(result['document']['confirmed_requirements'],fixture['inputs']['brief'])
        previous=next(s for s in fixture['inputs']['brief']['research_sources'] if s['source_id']=='web_24690ebe8edf')
        retained=next(s for s in result['research_sources'] if s['source_id']==previous['source_id'])
        self.assertEqual(retained['excerpt'],previous['excerpt']);self.assertEqual(retained['retrieved_at'],previous['retrieved_at'])
        self.assertEqual(retained['refresh_without_text']['retrieval_status'],'citation_only')
        self.assertEqual(fixture,original)
        self.assertNotIn('within 24 hours',json.dumps(result['document']['sections']))
        self.assertEqual(sum(schema is ResearchedRFP for schema,_ in agent.model.calls),2)

    def test_repeated_query_source_keeps_text_but_successful_refresh_replaces_it(self):
        old=deepcopy(RESEARCH[0]['sources'][0]);fresh={**old,'excerpt':'','retrieved_at':'2026-11-30','retrieval_status':'citation_only'}
        result=source_catalog([{'sources':[old]},{'sources':[fresh]}])[old['source_id']]
        self.assertEqual(result['excerpt'],old['excerpt']);self.assertEqual(result['retrieved_at'],old['retrieved_at'])
        replaced=source_catalog([{'sources':[old]},{'sources':[{**fresh,'excerpt':'New source text','retrieval_status':'retrieved_excerpt'}]}])[old['source_id']]
        self.assertEqual(replaced['excerpt'],'New source text');self.assertNotIn('refresh_without_text',replaced)
        self.assertNotIn('refresh_without_text',old)
        with self.assertRaisesRegex(ValueError,'different URLs'):
            source_catalog([{'sources':[old,{**fresh,'url':'https://different.example.org'}]}])

    async def test_genuinely_missing_source_still_blocks_and_each_issue_appears_once(self):
        fixture=recorded()
        for source in fixture['inputs']['brief']['research_sources']:
            if source['source_id']=='web_24690ebe8edf': source['excerpt']=''
        missing=[o['requirement'] for o in fixture['draft']['obligations'][:2]]
        fixture['draft']['unresolved_issues']=[missing[0],missing[0].upper(),missing[1]]
        result=(await ProcurementRFPAuthor(ModelDouble(brief_for(cases()[0]),draft=fixture['draft']),SnapshotSearch(fixture['research'])).run(fixture['inputs']))['__agent_result__']
        self.assertFalse(result['requires_buyer_approval']);self.assertEqual(result['selected_suppliers'],[])
        for requirement in missing: self.assertEqual(' '.join(result['research_gaps']).casefold().count(requirement.casefold()),1)
        self.assertEqual(result['__execution_status__'], 'failed')
        self.assertTrue(result['requires_buyer_retry'])

    async def test_resolution_matches_normalized_requirement_and_jurisdiction_without_weakening_prior_rules(self):
        brief=brief_for(cases()[2]);brief['obligations'][0]['verification']='needs_review'
        confirmed=compile_brief(cases()[2][0],{},ProcurementBrief.model_validate(brief),RESEARCH)['proposed_requirements']
        resolved={**brief['obligations'][0],'requirement':'  '+brief['obligations'][0]['requirement'].upper()+'  ',
                  'verification':'sourced_requirement'}
        draft={'title':'RFP','sections':[{'title':'Scope','text':'Keep confirmed requirements.'}],'obligations':[resolved],
               'unresolved_issues':[],'compliance_research_complete':True,'compliance_assessment':'Applicability established in this synthetic test.'}
        inputs={'request':cases()[2][0],'brief':confirmed,'recipients':[{'vendor_id':'x','name':'Test'}]}
        model=ModelDouble(brief,draft=draft);agent=ProcurementRFPAuthor(model,SearchDouble())
        result=(await agent.run(inputs))['__agent_result__'];self.assertTrue(result['requires_buyer_approval'])
        resolved['jurisdiction']='Different jurisdiction'
        blocked=(await agent.run(inputs))['__agent_result__'];self.assertFalse(blocked['requires_buyer_approval'])

    async def test_model_reported_scope_gaps_remain_blocking_with_available_sources(self):
        fixture=recorded();fixture['draft']['unresolved_issues']=['Confirm the actual sites','  Confirm the actual sites  ']
        fixture['draft']['compliance_research_complete']=False
        fixture['draft']['buyer_questions']=[{'field_id':'sites','issue':'conflicting',
            'question':'Confirm the actual sites','reason':'The supplied site identities conflict with the stated scope in this synthetic test.'}]
        result=(await ProcurementRFPAuthor(ModelDouble(brief_for(cases()[0]),draft=fixture['draft']),SnapshotSearch(fixture['research'])).run(fixture['inputs']))['__agent_result__']
        self.assertFalse(result['requires_buyer_approval']);self.assertEqual(result['reason'].count('Confirm the actual sites'),1)

    async def test_recorded_source_refresh_completes_graph_only_after_final_rfp_approval(self):
        fixture=recorded();case=cases()[0];brief=brief_for(case);brief['obligations']=fixture['draft']['obligations']
        model=RepairingRecordedDraft(brief,draft=fixture['draft'])
        initial=[{'query':'Initial requirement evidence','sources':[*fixture['inputs']['brief']['research_sources'],*RESEARCH[0]['sources']]}]
        with tempfile.TemporaryDirectory(prefix='rfp-source-refresh-') as directory, patch.dict('os.environ',{'PROCUREMENT_QUOTE_DB':str(Path(directory)/'quotes.sqlite')}):
            hub=build_demo_hub()
            for key,agent in [('procurement_requirements_researcher',ProcurementRequirementsResearcher(model,SnapshotSearch(initial))),
                              ('procurement_supplier_researcher',ProcurementSupplierResearcher(model,SnapshotSearch(initial))),
                              ('procurement_rfp_author',ProcurementRFPAuthor(model,SnapshotSearch(fixture['research'])))]:
                hub._registrations[key]=replace(hub._registrations[key],runtime=agent)
            planner=_ModelDouble([generic_plan()],[OutcomeAssessment(decision='complete',reason='Premature') for _ in range(12)])
            graph=_Harness(hub,planner,directory);run='recorded-source-refresh'
            async def collect(stream): return _result([event async for event in stream])
            planned=await collect(graph.stream(case[0],run_id=run));self.assertEqual(planned['status'],'awaiting_plan_approval')
            form=await collect(graph.stream_resume(run,True));values=form['approval']['proposed_value'];values['specifications'].update(case[3])
            recipients=await collect(graph.stream_resume(run,{'approved':True,'context_patch':{'procurement_brief':values}}))
            rfp=await collect(graph.stream_resume(run,{'approved':True,'context_patch':{'procurement_recipients':recipients['approval']['proposed_value']}}))
            self.assertEqual(rfp['status'],'awaiting_agent_approval');self.assertNotIn('dispatch',rfp['outputs'])
            self.assertEqual(len(rfp['approval']['result']['document']['mandatory_compliance_requirements']),6)
            graph=_Harness(hub,planner,directory)
            final=await collect(graph.stream_resume(run,True))
            self.assertEqual(final['status'],'completed');self.assertTrue(final['outputs']['dispatch']['result']['distribution_complete'])
            self.assertEqual(final['outputs']['dispatch']['result']['dispatch_status'],'simulated_not_sent')
