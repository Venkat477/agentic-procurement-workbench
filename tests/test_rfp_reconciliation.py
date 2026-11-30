"""RFP evidence takes precedence over prose repair; corrections retain provenance."""
from copy import deepcopy
import json
from pathlib import Path
from dataclasses import replace
import tempfile
import unittest
from unittest.mock import patch

from langchain_core.utils.function_calling import convert_to_openai_function

from procurement_poc.procurement_research import ProcurementRFPAuthor, ProcurementRequirementsResearcher, ProcurementSupplierResearcher
from procurement_poc.research_contracts import ResearchedRFP
from procurement_poc.rfp_constraints import validate_rfp_constraints
from procurement_poc.rfp_evidence import assess_rfp_evidence, brief_with_requirement_ids, requirement_id
from procurement_poc.registry import build_demo_hub
from support.research import ModelDouble, brief_for, cases, SOURCE, RESEARCH, generic_plan
from test_research_evidence import SnapshotSearch
from support.workflow import _Harness, _ModelDouble, _result, OutcomeAssessment


def recorded():
    return json.loads((Path(__file__).parent / 'fixtures/trace_db1d6c68.json').read_text())


def resolved_draft(fixture):
    """A controlled, source-backed model resolution; no live legal conclusion."""
    draft = deepcopy(fixture['repaired_draft'])
    for section in draft['sections']:
        section['text'] = section['text'].replace('- Maintain at least 99.9% uptime for telemetry systems and 24/7 alert monitoring.', '')
    for obligation in draft['obligations']:
        obligation.update(source_ids=['web_test'], verification='sourced_requirement')
    prior = fixture['inputs']['brief']['compliance_requirements'][3]
    draft['obligations'][3]['requirement'] = prior['requirement'].replace('within 24 hours', 'in less than 24 hours')
    draft['compliance_assessment'] = 'Synthetic test applicability evidence; supplier qualifications remain unverified.'
    draft['requirement_resolutions'] = [{'prior_requirement_id':requirement_id(prior), 'replacement_index':3,
        'reason':'Correct the earlier service-level paraphrase to match the confirmed buyer requirement, using the supplied test evidence.'}]
    return ResearchedRFP.model_validate(draft)


class RFPReconciliationTests(unittest.IsolatedAsyncioTestCase):
    async def test_recorded_unresolved_obligations_win_over_contradictory_completion_flag_and_wording(self):
        fixture = recorded()
        for key in ('initial_draft', 'repaired_draft'):
            with self.subTest(draft=key):
                original = deepcopy(fixture['inputs'])
                model = ModelDouble(brief_for(cases()[0]), draft=fixture[key])
                result = (await ProcurementRFPAuthor(model, SnapshotSearch(fixture['research'])).run(fixture['inputs']))['__agent_result__']
                self.assertEqual(result['status'], 'blocked_pending_evidence')
                self.assertFalse(result['requires_buyer_approval'])
                self.assertEqual(result['document'], {})
                self.assertEqual(sum(schema is ResearchedRFP for schema, _ in model.calls), 2)
                self.assertEqual(result['__execution_status__'], 'failed')
                self.assertTrue(result['requires_buyer_retry'])
                for obligation in fixture[key]['obligations']:
                    self.assertEqual(result['research_gaps'].count(obligation['requirement']), 1)
                self.assertEqual(fixture['inputs'], original)

    def test_unconfirmed_numeric_sla_is_rejected_but_standard_identifiers_are_not_limits(self):
        fixture = recorded()
        draft = ResearchedRFP.model_validate(fixture['repaired_draft'])
        draft.obligations = []
        draft.compliance_assessment = 'Synthetic applicability assessment.'
        with self.assertRaisesRegex(ValueError, 'unconfirmed numeric'):
            validate_rfp_constraints(draft, fixture['inputs']['brief'])
        draft.sections = [type(draft.sections[0])(title='Evidence', text='Provide ISO 9001 and 21 CFR Part 11 evidence. Keep replacement under 24 hours.')]
        validate_rfp_constraints(draft, fixture['inputs']['brief'])

    def test_corrected_wording_keeps_explicit_identity_and_missing_evidence_stays_blocking(self):
        fixture = recorded(); brief = fixture['inputs']['brief']; original = deepcopy(brief)
        draft = resolved_draft(fixture)
        sources = {'web_test': SOURCE}
        tagged = brief_with_requirement_ids(brief)
        self.assertEqual(tagged['compliance_requirements'][3]['requirement_id'], draft.requirement_resolutions[0].prior_requirement_id)
        assessment = assess_rfp_evidence(draft, brief, sources | {s['source_id']:s for s in brief['research_sources']})
        self.assertTrue(assessment.ready)
        self.assertEqual(assessment.resolutions[0]['original_requirement'],brief['compliance_requirements'][3])
        self.assertIn('less than 24',assessment.obligations[3]['requirement'])
        no_link = draft.model_copy(update={'requirement_resolutions':[]})
        blocked = assess_rfp_evidence(no_link, brief, sources | {s['source_id']:s for s in brief['research_sources']})
        self.assertFalse(blocked.ready)
        self.assertIn(brief['compliance_requirements'][3]['requirement'],blocked.issues)
        empty = {'web_test':{**SOURCE,'excerpt':''}} | {s['source_id']:s for s in brief['research_sources']}
        blocked = assess_rfp_evidence(draft, brief, empty)
        self.assertFalse(blocked.ready)
        self.assertEqual(len(blocked.issues),4)
        self.assertEqual(brief,original)

    def test_resolution_links_cannot_forge_identity_jurisdiction_or_replace_established_rules(self):
        fixture = recorded(); brief = fixture['inputs']['brief']; draft = resolved_draft(fixture)
        sources = {'web_test':SOURCE} | {s['source_id']:s for s in brief['research_sources']}
        for update in ({'prior_requirement_id':'invented'}, {'replacement_index':23}):
            candidate = draft.model_copy(deep=True)
            candidate.requirement_resolutions[0] = candidate.requirement_resolutions[0].model_copy(update=update)
            with self.subTest(update=update), self.assertRaises(ValueError):
                assess_rfp_evidence(candidate, brief, sources)
        duplicate = draft.model_copy(deep=True)
        duplicate.requirement_resolutions *= 2
        with self.assertRaisesRegex(ValueError,'unique'): assess_rfp_evidence(duplicate, brief, sources)
        other_country = draft.model_copy(deep=True); other_country.obligations[3].jurisdiction='Different jurisdiction'
        with self.assertRaisesRegex(ValueError,'jurisdiction'): assess_rfp_evidence(other_country, brief, sources)
        locked = deepcopy(brief); locked['compliance_requirements'][3]['verification']='sourced_requirement'
        with self.assertRaisesRegex(ValueError,'established'): assess_rfp_evidence(draft, locked, sources)
        forged = draft.model_copy(deep=True); forged.obligations[3].source_ids=['invented-source']
        with self.assertRaisesRegex(ValueError,'not returned'): assess_rfp_evidence(forged,brief,sources)

    def test_numeric_limits_need_confirmed_values_or_applicable_source_supported_obligations(self):
        fixture=recorded();draft=resolved_draft(fixture);draft.obligations=[];draft.requirement_resolutions=[]
        draft.sections=[type(draft.sections[0])(title='Service',text='Maintain at least 99.9% uptime.')]
        brief={'specifications':{}}
        source={**SOURCE,'excerpt':'Applicable service availability must be at least 99.9%.'}
        with self.assertRaisesRegex(ValueError,'unconfirmed numeric'):
            validate_rfp_constraints(draft,brief,sources={'web_test':source})
        obligation={'requirement':'Maintain at least 99.9% uptime.','applicability':'Synthetic applicable standard.',
                    'jurisdiction':'Test','source_ids':['web_test'],'verification':'sourced_requirement'}
        validate_rfp_constraints(draft,brief,obligations=[obligation],sources={'web_test':source})
        with self.assertRaisesRegex(ValueError,'unconfirmed numeric'):
            validate_rfp_constraints(draft,brief,obligations=[obligation],sources={'web_test':SOURCE})
        validate_rfp_constraints(draft,{'specifications':{'availability':'at least 99.9% uptime'}})

    def test_numeric_form_answers_keep_units_and_schema_links_remain_native_and_optional_for_legacy(self):
        draft = resolved_draft(recorded())
        draft.obligations = []; draft.requirement_resolutions = []
        draft.sections = [type(draft.sections[0])(title='Delivery', text='Deliver within 10 days (within 240 hours).')]
        validate_rfp_constraints(draft, {'specifications': {'max_delivery_days': 10}})
        draft.sections[0].text = 'Maintain at least 10% uptime.'
        with self.assertRaisesRegex(ValueError, 'unconfirmed numeric'):
            validate_rfp_constraints(draft, {'specifications': {'max_delivery_days': 10}})
        draft.sections[0].text = 'Deliver within 10 days.'
        validate_rfp_constraints(draft, {'specifications': {'delivery': 10}})
        self.assertEqual(ResearchedRFP.model_validate(recorded()['initial_draft']).requirement_resolutions, [])
        schema = convert_to_openai_function(ResearchedRFP, strict=True)['parameters']
        self.assertIn('requirement_resolutions', schema['required'])
        links = schema['properties']['requirement_resolutions']
        self.assertNotIn('default', links)
        self.assertFalse(links['items']['additionalProperties'])
        invalid = resolved_draft(recorded()).model_dump()
        invalid['requirement_resolutions'][0]['replacement_index'] = True
        with self.assertRaises(ValueError): ResearchedRFP.model_validate(invalid)

    async def test_resolved_trace_reaches_restored_final_approval_and_unresolved_trace_never_does(self):
        fixture=recorded();case=cases()[0]
        for ready in (False,True):
            with self.subTest(ready=ready), tempfile.TemporaryDirectory(prefix='rfp-reconcile-') as directory, patch.dict('os.environ',{'PROCUREMENT_QUOTE_DB':str(Path(directory)/'quotes.sqlite')}):
                brief=brief_for(case)
                brief['obligations']=deepcopy(fixture['inputs']['brief']['compliance_requirements'])
                for obligation in brief['obligations']: obligation['source_ids']=['web_test']
                draft=resolved_draft(fixture).model_dump() if ready else deepcopy(fixture['repaired_draft'])
                if not ready:
                    for obligation in draft['obligations']: obligation['source_ids']=['web_test']
                model=ModelDouble(brief,draft=draft); hub=build_demo_hub()
                for agent_id,runtime in [('procurement_requirements_researcher',ProcurementRequirementsResearcher),
                                         ('procurement_supplier_researcher',ProcurementSupplierResearcher),('procurement_rfp_author',ProcurementRFPAuthor)]:
                    hub._registrations[agent_id]=replace(hub._registrations[agent_id],runtime=runtime(model,SnapshotSearch(RESEARCH)))
                planner=_ModelDouble([generic_plan()],[OutcomeAssessment(decision='complete',reason='Check evidence barriers') for _ in range(8)])
                graph=_Harness(hub,planner,directory);run='reconciliation'
                async def collect(stream): return _result([e async for e in stream])
                initial=await collect(graph.stream(case[0],run_id=run));self.assertEqual(initial['status'],'awaiting_plan_approval')
                form=await collect(graph.stream_resume(run,True));values=form['approval']['proposed_value'];values['specifications'].update(case[3])
                recipients=await collect(graph.stream_resume(run,{'approved':True,'context_patch':{'procurement_brief':values}}))
                selected=recipients['approval']['proposed_value']
                result=await collect(graph.stream_resume(run,{'approved':True,'context_patch':{'procurement_recipients':selected}}))
                self.assertNotIn('dispatch',result['outputs'])
                if not ready:
                    self.assertEqual(result['status'],'awaiting_clarification')
                    self.assertTrue(result['approval']['can_retry_agent'])
                    self.assertEqual(sum(schema is ResearchedRFP for schema,_ in model.calls),2)
                    stopped=await collect(graph.stream_resume(run,False));self.assertEqual(stopped['status'],'cancelled')
                    self.assertNotIn('dispatch',stopped['outputs'])
                    continue
                self.assertEqual(result['status'],'awaiting_agent_approval')
                doc=result['approval']['result']['document']
                self.assertEqual(doc['confirmed_requirements'],values)
                self.assertEqual(doc['invited_suppliers'],selected)
                self.assertIn('less than 24',doc['mandatory_compliance_requirements'][3]['requirement'])
                self.assertNotIn('99.9',json.dumps(doc['sections']))
                self.assertEqual(len(doc['requirement_resolutions']),1)
                graph=_Harness(hub,planner,directory)
                final=await collect(graph.stream_resume(run,True))
                self.assertEqual(final['status'],'completed')
                self.assertEqual(final['outputs']['dispatch']['result']['supplier_count'],len(selected))
                self.assertIn('No email',final['answer'])
