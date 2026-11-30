"""Recorded intake failure plus shared provenance and tentative-classification boundaries."""
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from procurement_poc.evidence_contract import evidence_response_schema
from procurement_poc.intake_profiles import compile_profiled_brief, intake_response_schema, select_intake_profile
from procurement_poc.procurement_research import ProcurementRequirementsResearcher, ProcurementSupplierResearcher, ProcurementRFPAuthor
from procurement_poc.research_contracts import ProcurementBrief, SupplierResearch, ResearchedRFP, ComplianceObligation
from procurement_poc.research_evidence import source_catalog
from procurement_poc.rfp_evidence import assess_rfp_evidence, requirement_id
from procurement_poc.registry import build_demo_hub
from procurement_poc.workflow.validation import WorkflowValidation
from support.research import ModelDouble, SOURCE, cases, generic_plan
from test_trace_research_feedback import RecordedSearch
from support.workflow import _Harness, _ModelDouble, _result, OutcomeAssessment


def recorded():
    return json.loads((Path(__file__).parent / 'fixtures/trace_6cd54a6c.json').read_text())


def compiled(fixture):
    return compile_profiled_brief(fixture['request'], {}, ProcurementBrief.model_validate(fixture['draft']),
                                 fixture['research'], profile=select_intake_profile(fixture['request']))


QUOTE = 'Synthetic scope evidence: this test recommendation is voluntary for the specified service.'
EVIDENCE = {**SOURCE, 'excerpt': SOURCE['excerpt'] + ' ' + QUOTE}


def corrected(brief):
    obligations = [{key: value for key, value in item.items() if key in ComplianceObligation.model_fields}
                   for item in brief['compliance_requirements']]
    for obligation in obligations:
        obligation.update(source_ids=['web_test'], verification='sourced_requirement')
    obligations[0].update(kind='buyer_requirement', buyer_field_ids=['certification'],
                          requirement=brief['specifications']['certification'], response_evidence='Provide certification evidence with the proposal.')
    return {'title': 'Synthetic clinical RFP', 'sections': [], 'obligations': obligations,
            'compliance_research_complete': True, 'compliance_assessment': 'Controlled test evidence; no live legal conclusion.',
            'unresolved_issues': [], 'requirement_resolutions': [{
                'prior_requirement_id': requirement_id(brief['compliance_requirements'][0]), 'replacement_index': 0,
                'reason': 'The synthetic scope evidence corrects the tentative statutory classification. The exact buyer certification requirement remains binding.',
                'classification_evidence': [{'source_id': 'web_test', 'quote': QUOTE}]}]}


class EvidenceContractTests(unittest.IsolatedAsyncioTestCase):
    def test_all_three_wire_contracts_constrain_every_source_reference_including_empty_catalog(self):
        schemas = [intake_response_schema(select_intake_profile(cases()[0][0])), SupplierResearch, ResearchedRFP]
        for model in schemas:
            for ids in (['web_actual'], []):
                with self.subTest(model=model.__name__, ids=ids):
                    schema = evidence_response_schema(model, ids)
                    seen = []
                    def check(node):
                        if isinstance(node, list):
                            for value in node: check(value)
                        if not isinstance(node, dict): return
                        for name, field in node.get('properties', {}).items():
                            if name == 'source_ids':
                                self.assertEqual(field['items']['enum'], ids or ['NO_SOURCE_AVAILABLE'])
                                if not ids: self.assertEqual(field['maxItems'], 0)
                                seen.append(name)
                            elif name in {'source_id', 'website_source_id', 'email_source_id'}:
                                choices = field.get('enum') or next((v.get('enum') for v in field.get('anyOf', []) if 'enum' in v), None)
                                self.assertTrue(choices == (ids or ['NO_SOURCE_AVAILABLE']) or (not ids and field.get('type') == 'null'))
                                seen.append(name)
                        for value in node.values(): check(value)
                    check(schema)
                    self.assertTrue(seen)
                    self.assertNotIn('$ref', json.dumps(schema))
                    if model is SupplierResearch and not ids:
                        self.assertEqual(schema['properties']['candidates']['maxItems'], 0)

    async def test_recorded_bad_citation_preserves_intake_but_retains_immutable_unresolved_claim(self):
        fixture = recorded(); original = deepcopy(fixture)
        for draft in ('draft', 'repaired_draft'):
            model = ModelDouble(fixture[draft]); search = RecordedSearch(fixture['research'])
            result = (await ProcurementRequirementsResearcher(model, search).run({'request': fixture['request'], 'context': {}}))['__agent_result__']
            self.assertEqual(set(result['missing_requirements']), set(cases()[0][3]))
            proposal = result['proposed_requirements']; claim = proposal['compliance_requirements'][0]
            self.assertEqual(proposal['specifications']['replacement'], '< 24-hour excursion replacement')
            self.assertEqual(claim['requirement'], fixture[draft]['obligations'][0]['requirement'])
            self.assertEqual(claim['invalid_source_ids'], ['web_legaldev.in'])
            self.assertNotIn('web_legaldev.in', claim['source_ids'])
            self.assertIn('web_legaldev.in', claim['reported_source_ids'])
            self.assertEqual(claim['verification'], 'needs_review')
            self.assertFalse(result['research_complete'])
            self.assertEqual(len(search.calls), 1)
            payload = model.calls[-1][1]
            self.assertNotIn('web_legaldev.in', payload['available_source_ids'])
            self.assertIn('web_f4db3a138a90', payload['available_source_ids'])
            proposal['specifications'].update(cases()[0][3])
            WorkflowValidation._validate_json_schema_value(proposal, result['confirmation_schema'], 'brief')
            proposal['compliance_requirements'] = []
            with self.assertRaises(ValueError):
                WorkflowValidation._validate_json_schema_value(proposal, result['confirmation_schema'], 'brief')
        self.assertEqual(fixture, original)

    def test_missing_research_never_fabricates_evidence_or_waives_field_validation(self):
        fixture = recorded(); fixture['research'] = []
        fixture['draft']['obligations'][0].update(source_ids=[], verification='needs_review')
        result = compiled(fixture)
        self.assertFalse(result['research_complete'])
        self.assertEqual(result['research_sources'], [])
        fixture['draft']['fields'][0].update(source_ids=['web_invented'])
        with self.assertRaisesRegex(ValueError, 'web_invented'):
            compiled(fixture)

    def test_tentative_legal_correction_needs_audited_quote_and_cannot_weaken_established_or_buyer_rules(self):
        fixture = recorded(); brief = compiled(fixture)['proposed_requirements']
        brief['specifications'].update(cases()[0][3])
        sources = source_catalog([*fixture['research'], {'sources': [EVIDENCE]}])
        draft = corrected(brief)
        original = deepcopy((brief, sources))
        result = assess_rfp_evidence(ResearchedRFP.model_validate(draft), brief, sources)
        self.assertTrue(result.ready)
        self.assertTrue(result.resolutions[0]['classification_changed'])
        self.assertEqual(result.resolutions[0]['original_requirement'], brief['compliance_requirements'][0])
        self.assertEqual(result.obligations[0]['requirement'], brief['specifications']['certification'])
        advisory = deepcopy(draft)
        advisory['obligations'][0].update(kind='recommendation', buyer_field_ids=[], requirement='Optional synthetic quality practice')
        optional = assess_rfp_evidence(ResearchedRFP.model_validate(advisory), brief, sources)
        self.assertTrue(optional.ready)
        self.assertEqual(optional.obligations[0]['kind'], 'recommendation')
        self.assertEqual(brief['specifications']['certification'], original[0]['specifications']['certification'])
        for variant in ('missing_quote', 'invented_quote', 'bad_source', 'empty_text', 'established', 'other_jurisdiction', 'unknown_buyer', 'unclassified', 'blank_reason'):
            candidate, prior, catalog = deepcopy(draft), deepcopy(brief), deepcopy(sources)
            resolution = candidate['requirement_resolutions'][0]
            if variant == 'missing_quote': resolution['classification_evidence'] = []
            if variant == 'invented_quote': resolution['classification_evidence'][0]['quote'] = 'Invented supporting passage'
            if variant == 'bad_source': resolution['classification_evidence'][0]['source_id'] = 'web_typo'
            if variant == 'empty_text': catalog['web_test']['excerpt'] = ''
            if variant == 'established': prior['compliance_requirements'][0]['verification'] = 'sourced_requirement'
            if variant == 'other_jurisdiction': candidate['obligations'][0]['jurisdiction'] = 'Different country'
            if variant == 'unknown_buyer': candidate['obligations'][0]['buyer_field_ids'] = ['invented']
            if variant == 'unclassified': candidate['obligations'][0]['kind'] = 'unclassified'
            if variant == 'blank_reason': resolution['reason'] = ' '
            with self.subTest(variant=variant), self.assertRaises(ValueError):
                assess_rfp_evidence(ResearchedRFP.model_validate(candidate), prior, catalog)
        omitted = deepcopy(draft); omitted['requirement_resolutions'] = []
        self.assertFalse(assess_rfp_evidence(ResearchedRFP.model_validate(omitted), brief, sources).ready)
        # Exact confirmed text, not the proposed weakened paraphrase, is issued.
        draft['obligations'][0].update(buyer_field_ids=['replacement'], requirement='Replacement or corrective action within 24 hours')
        result = assess_rfp_evidence(ResearchedRFP.model_validate(draft), brief, sources)
        self.assertEqual(result.obligations[0]['requirement'], '< 24-hour excursion replacement')
        self.assertEqual((brief, sources), original)

    async def test_recorded_intake_through_restored_gates_blocks_or_issues_exact_approved_demo_rfp(self):
        fixture = recorded()
        for resolve in (False, True):
            with self.subTest(resolve=resolve), tempfile.TemporaryDirectory(prefix='evidence-journey-') as temp:
                with patch.dict('os.environ', {'PROCUREMENT_QUOTE_DB': str(Path(temp) / 'quotes.sqlite')}):
                    brief = compiled(fixture)['proposed_requirements']; draft = corrected(brief)
                    if not resolve:
                        draft['requirement_resolutions'] = []
                    model = ModelDouble(fixture['draft'], draft=draft)
                    search = RecordedSearch([*fixture['research'], {'sources': [EVIDENCE]}])
                    hub = build_demo_hub(); calls = []; invoke = hub.invoke_versioned
                    async def record(agent, *args):
                        calls.append(agent); return await invoke(agent, *args)
                    hub.invoke_versioned = record
                    for key, runtime in [('procurement_requirements_researcher', ProcurementRequirementsResearcher),
                                         ('procurement_supplier_researcher', ProcurementSupplierResearcher),
                                         ('procurement_rfp_author', ProcurementRFPAuthor)]:
                        hub._registrations[key] = replace(hub._registrations[key], runtime=runtime(model, search))
                    planner = _ModelDouble([generic_plan()], [OutcomeAssessment(decision='complete', reason='Premature completion') for _ in range(10)])
                    graph = _Harness(hub, planner, temp)
                    async def collect(stream):
                        events = []
                        async for event in stream:
                            events.append(event)
                            if event.get('event') == 'agent_failed' and event.get('step_id') == 'dispatch':
                                self.fail(event.get('error_message'))
                        return _result(events)
                    initial = await collect(graph.stream(fixture['request'], run_id='clinical'))
                    self.assertEqual(initial['status'], 'awaiting_plan_approval'); self.assertEqual(calls, [])
                    form = await collect(graph.stream_resume('clinical', True))
                    self.assertEqual(form['approval']['input_key'], 'procurement_brief')
                    confirmed = deepcopy(form['approval']['proposed_value']); confirmed['specifications'].update(cases()[0][3])
                    suppliers = await collect(graph.stream_resume('clinical', {'approved': True, 'context_patch': {'procurement_brief': confirmed}}))
                    self.assertEqual(suppliers['approval']['input_key'], 'procurement_recipients')
                    recipients = suppliers['approval']['proposed_value']
                    graph = _Harness(hub, planner, temp)
                    rfp = await collect(graph.stream_resume('clinical', {'approved': True, 'context_patch': {'procurement_recipients': recipients}}))
                    self.assertNotIn('procurement_rfp_distribution', calls)
                    if not resolve:
                        self.assertEqual(rfp['status'], 'awaiting_clarification')
                        self.assertEqual(rfp['outputs']['rfp']['result']['document'], {})
                        self.assertTrue(rfp['approval']['can_retry_agent'])
                        continue
                    self.assertEqual(rfp['status'], 'awaiting_agent_approval')
                    document = rfp['approval']['result']['document']
                    self.assertEqual(document['confirmed_requirements'], confirmed)
                    self.assertEqual(document['invited_suppliers'], recipients)
                    self.assertTrue(document['requirement_resolutions'][0]['classification_changed'])
                    self.assertIn('< 24-hour excursion replacement', json.dumps(document['sections']))
                    graph = _Harness(hub, planner, temp)
                    final = await collect(graph.stream_resume('clinical', True))
                    self.assertEqual(final['status'], 'completed')
                    self.assertEqual(calls.count('procurement_rfp_distribution'), 1)
                    self.assertEqual(final['outputs']['dispatch']['result']['supplier_count'], len(recipients))
                    self.assertEqual(calls.count('procurement_requirements_researcher'), 1)

