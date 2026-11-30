"""A solicitation is not supplier qualification or exhaustive advisory research."""
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from langchain_core.utils.function_calling import convert_to_openai_function
from procurement_poc.procurement_research import ProcurementRFPAuthor, ProcurementRequirementsResearcher, ProcurementSupplierResearcher
from procurement_poc.research_contracts import ResearchedRFP, ProcurementBrief, compile_brief
from procurement_poc.rfp_evidence import assess_rfp_evidence, requirement_id
from procurement_poc.rfp_constraints import validate_rfp_constraints
from procurement_poc.rfp_document import rendered_sections, solicitation_sections
from procurement_poc.research_evidence import source_catalog
from procurement_poc.registry import build_demo_hub
from support.research import SOURCE, cases, brief_for, generic_plan
from test_research_evidence import RepairingRecordedDraft
from support.workflow import _Harness, _ModelDouble, _result, OutcomeAssessment


def recorded():
    return json.loads((Path(__file__).parent / 'fixtures/trace_38fa54e0.json').read_text())


def classified(fixture):
    result = deepcopy(fixture['followup_draft'])
    result['obligations'][2].update(kind='recommendation', buyer_field_ids=[],
        response_evidence='Describe proposed calibration and validation evidence with the supplier proposal.')
    result['unresolved_issues'] = [{'detail': result['unresolved_issues'][0], 'stage': 'recommendation', 'obligation_indexes': [2]}]
    result['requirement_resolutions'] = [{'prior_requirement_id': requirement_id(fixture['inputs']['brief']['compliance_requirements'][2]),
        'replacement_index': 2, 'reason': 'The earlier unclassified item was described as recommended. Preserve the buyer telemetry requirement separately; request proposed calibration evidence with bids, without asserting an unidentified statutory certification.'}]
    return result


class RecordedSearch:
    def __init__(self, fixture): self.fixture = fixture; self.queries = []
    async def search(self, query):
        self.queries.append(query)
        return {'query': query, 'sources': [*self.fixture['inputs']['brief']['research_sources'], SOURCE,
            *(s for r in self.fixture['research'] for s in r['sources'])]}


class RequirementPurposeTests(unittest.IsolatedAsyncioTestCase):
    def test_recorded_advisory_can_remain_unverified_without_blocking_or_weakening_confirmed_scope(self):
        fixture = recorded(); brief = fixture['inputs']['brief']; original = deepcopy(brief)
        sources = source_catalog(fixture['research'], brief['research_sources'])
        old = assess_rfp_evidence(ResearchedRFP.model_validate(fixture['initial_draft']), brief, sources)
        self.assertFalse(old.ready)
        self.assertEqual(old.issues, [brief['compliance_requirements'][2]['requirement']])
        draft = ResearchedRFP.model_validate(classified(fixture))
        new = assess_rfp_evidence(draft, brief, sources)
        self.assertTrue(new.ready)
        self.assertEqual(new.obligations[2]['verification'], 'needs_review')
        self.assertEqual(new.deferred_issues[0]['stage'], 'recommendation')
        self.assertEqual(new.obligations[2]['requirement'], brief['compliance_requirements'][2]['requirement'])
        self.assertEqual(brief, original)
        self.assertEqual(brief['specifications']['replacement'], '< 24-hour excursion replacement')

    def test_classification_links_and_deferred_issues_cannot_hide_legal_scope_or_unlinked_gaps(self):
        fixture = recorded(); brief = fixture['inputs']['brief']
        sources = source_catalog(fixture['research'], brief['research_sources'])
        payload = classified(fixture)
        automatic = deepcopy(payload); automatic['requirement_resolutions'] = []
        resolved = assess_rfp_evidence(ResearchedRFP.model_validate(automatic), brief, sources)
        self.assertTrue(resolved.ready)
        self.assertEqual(resolved.resolutions[0]['link_origin'], 'exact_text_and_jurisdiction')
        for variant in ('established', 'classified_legal', 'bad_index', 'no_index', 'legal_as_advisory'):
            candidate = deepcopy(payload); prior = deepcopy(brief)
            if variant == 'established': prior['compliance_requirements'][2]['verification'] = 'sourced_requirement'
            if variant == 'classified_legal': prior['compliance_requirements'][2]['kind'] = 'legal_requirement'
            if variant == 'bad_index': candidate['unresolved_issues'][0]['obligation_indexes'] = [-1]
            if variant == 'no_index': candidate['unresolved_issues'][0]['obligation_indexes'] = []
            if variant == 'legal_as_advisory': candidate['unresolved_issues'][0]['obligation_indexes'] = [0]
            with self.subTest(variant=variant), self.assertRaises(ValueError):
                assess_rfp_evidence(ResearchedRFP.model_validate(candidate), prior, sources)
        payload['unresolved_issues'].append('A genuine unresolved scope/applicability fact')
        self.assertFalse(assess_rfp_evidence(ResearchedRFP.model_validate(payload), brief, sources).ready)
        payload['unresolved_issues'] = [{'detail': 'Current licenses not submitted yet', 'stage': 'supplier_response', 'obligation_indexes': [0]}]
        self.assertTrue(assess_rfp_evidence(ResearchedRFP.model_validate(payload), brief, sources).ready)
        payload['obligations'][0]['verification'] = 'needs_review'
        with self.assertRaisesRegex(ValueError, 'legal applicability'):
            assess_rfp_evidence(ResearchedRFP.model_validate(payload), brief, sources)

    def test_buyer_conditions_cannot_invent_calibration_or_missing_values_and_numeric_checks_still_apply(self):
        fixture = recorded(); brief = fixture['inputs']['brief']; payload = classified(fixture)
        sources = source_catalog(fixture['research'], brief['research_sources'])
        payload['obligations'][2].update(kind='buyer_requirement', buyer_field_ids=['telemetry'])
        payload['unresolved_issues'] = []
        evidence = assess_rfp_evidence(ResearchedRFP.model_validate(payload), brief, sources)
        self.assertTrue(evidence.ready)
        self.assertEqual(evidence.obligations[2]['requirement'], brief['specifications']['telemetry'])
        self.assertIn('calibrated', evidence.obligations[2]['proposed_wording'])
        self.assertNotIn('calibrated', evidence.obligations[2]['requirement'])
        payload['obligations'][2]['requirement'] = brief['specifications']['telemetry']
        self.assertTrue(assess_rfp_evidence(ResearchedRFP.model_validate(payload), brief, sources).ready)
        payload['obligations'][2]['buyer_field_ids'] = ['invented']
        with self.assertRaisesRegex(ValueError, 'unavailable specification'):
            assess_rfp_evidence(ResearchedRFP.model_validate(payload), brief, sources)
        draft = ResearchedRFP.model_validate(classified(fixture))
        evidence = assess_rfp_evidence(draft, brief, sources)
        draft.sections[0].text = 'Replacement within 24 hours.'
        with self.assertRaisesRegex(ValueError, 'confirmed boundary'):
            validate_rfp_constraints(draft, brief, obligations=evidence.obligations, sources=sources)
        payload = classified(fixture); payload['sections'][0]['text'] = 'Maintain 2\x0208 \x00b0C.'
        with self.assertRaisesRegex(ValueError, 'control characters'):
            ResearchedRFP.model_validate(payload)

    def test_intake_and_native_schema_preserve_kind_and_legacy_issues_stay_conservative(self):
        fixture = recorded(); case = cases()[0]; brief = brief_for(case)
        brief['obligations'] = classified(fixture)['obligations']
        research = [{'query': 'Recorded sources', 'sources': fixture['inputs']['brief']['research_sources']}]
        result = compile_brief(case[0], {}, ProcurementBrief.model_validate(brief), research)
        self.assertEqual(result['proposed_requirements']['compliance_requirements'][2]['kind'], 'recommendation')
        self.assertEqual(result['proposed_requirements']['compliance_requirements'][2]['verification'], 'needs_review')
        schema = convert_to_openai_function(ResearchedRFP, strict=True)['parameters']
        for field in ('kind', 'buyer_field_ids', 'response_evidence'):
            self.assertIn(field, schema['properties']['obligations']['items']['required'])
        self.assertEqual(schema['properties']['unresolved_issues']['items']['type'], 'object')
        legacy = ResearchedRFP.model_validate(fixture['followup_draft'])
        self.assertEqual(legacy.unresolved_issues[0].stage, 'before_rfp')
        self.assertEqual(legacy.obligations[2].kind, 'unclassified')

    def test_confirmed_values_render_verbatim_and_unknown_references_never_reach_approval(self):
        fixture = recorded(); brief = fixture['inputs']['brief']
        draft = ResearchedRFP.model_validate(classified(fixture))
        draft.sections[0].text = 'Range: {{specifications.temperature}}. Replacement: {{specifications.replacement}}.'
        sections = rendered_sections(draft, brief)
        self.assertEqual(sections[0].text, 'Range: 2–8 °C. Replacement: < 24-hour excursion replacement.')
        self.assertIn('{{specifications.temperature}}', draft.sections[0].text)
        for token in ('{{specifications.unknown}}', '{{made_up}}'):
            draft.sections[0].text = token
            with self.subTest(token=token), self.assertRaises(ValueError): rendered_sections(draft, brief)
        draft.sections[0].text = '{{specifications.sites}}'
        special = deepcopy(brief); special['specifications']['sites'] = ['Site {{literal data}}']
        self.assertIn('Site {{literal data}}', rendered_sections(draft, special)[0].text)

    async def test_native_model_advisory_and_contradictory_narrative_produce_a_consistent_issued_schedule(self):
        fixture = recorded(); draft = fixture['native_draft']
        self.assertIn('or corrective action', json.dumps(draft['sections']))
        model = RepairingRecordedDraft(brief_for(cases()[0]), draft=draft)
        result = (await ProcurementRFPAuthor(model, RecordedSearch(fixture)).run(fixture['inputs']))['__agent_result__']
        self.assertEqual(result['status'], 'awaiting_buyer_approval')
        doc = result['document']; sections = {s['title']: s['text'] for s in doc['sections']}
        self.assertNotIn('or corrective action', json.dumps(doc['sections']))
        self.assertIn('Required transport temperature range(s): 2–8 °C', sections['Confirmed scope and service requirements'])
        self.assertIn('Contract duration (months): 12', sections['Confirmed scope and service requirements'])
        self.assertIn('< 24-hour excursion replacement', sections['Confirmed scope and service requirements'])
        self.assertNotIn('calibrat', sections['Supplier proposal requirements'])
        self.assertIn('calibrat', sections['Optional recommendations'])
        self.assertEqual(doc['recommended_practices'][0]['verification'], 'needs_review')
        self.assertEqual(doc['confirmed_requirements'], fixture['inputs']['brief'])
        self.assertEqual(len(doc['requirement_resolutions']), 1)
        large = {'specifications': {'custom_service_scope': 'x' * 6000}}
        self.assertIn(large['specifications']['custom_service_scope'], solicitation_sections(large, [], 'Custom service')[0]['text'])

    def test_request_quote_repair_identifies_the_field_without_accepting_abbreviated_evidence(self):
        case = cases()[0]; data = brief_for(case)
        field = next(f for f in data['fields'] if f['origin'] == 'request')
        field['provided_evidence'] = 'Source ... an abbreviated quote'
        with self.assertRaisesRegex(ValueError, 'Field ' + field['field_id'] + ': provided_evidence must be an exact contiguous quote'):
            compile_brief(case[0], {}, ProcurementBrief.model_validate(data), [{'query': 'Source', 'sources': [SOURCE]}])

    async def test_recorded_recommendation_reaches_restored_rfp_review_and_exact_simulated_recipients(self):
        fixture = recorded(); case = cases()[0]; search = RecordedSearch(fixture)
        draft = classified(fixture)
        direct = RepairingRecordedDraft(brief_for(case), draft=draft)
        result = (await ProcurementRFPAuthor(direct, search).run(fixture['inputs']))['__agent_result__']
        self.assertEqual(result['status'], 'awaiting_buyer_approval')
        self.assertEqual(len(search.queries), 1)
        self.assertEqual(len(result['document']['recommended_practices']), 1)
        self.assertEqual(len(result['document']['mandatory_compliance_requirements']), 2)
        self.assertEqual(result['document']['confirmed_requirements'], fixture['inputs']['brief'])
        with tempfile.TemporaryDirectory(prefix='requirement-purpose-') as directory, patch.dict('os.environ', {'PROCUREMENT_QUOTE_DB': str(Path(directory)/'quotes.sqlite')}):
            base_brief = brief_for(case); base_brief['obligations'] = deepcopy(fixture['inputs']['brief']['compliance_requirements'])
            model = RepairingRecordedDraft(base_brief, draft=draft); hub = build_demo_hub()
            for key, runtime in [('procurement_requirements_researcher', ProcurementRequirementsResearcher(model, search)),
                                 ('procurement_supplier_researcher', ProcurementSupplierResearcher(model, search)),
                                 ('procurement_rfp_author', ProcurementRFPAuthor(model, search))]:
                hub._registrations[key] = replace(hub._registrations[key], runtime=runtime)
            planner = _ModelDouble([generic_plan()], [OutcomeAssessment(decision='complete', reason='Premature') for _ in range(10)])
            graph = _Harness(hub, planner, directory); run = 'staged-evidence'
            async def collect(stream): return _result([e async for e in stream])
            await collect(graph.stream(case[0], run_id=run))
            form = await collect(graph.stream_resume(run, True))
            values = form['approval']['proposed_value']; values['specifications'].update(case[3])
            recipients = await collect(graph.stream_resume(run, {'approved': True, 'context_patch': {'procurement_brief': values}}))
            selected = recipients['approval']['proposed_value']
            review = await collect(graph.stream_resume(run, {'approved': True, 'context_patch': {'procurement_recipients': selected}}))
            self.assertEqual(review['status'], 'awaiting_agent_approval')
            self.assertNotIn('dispatch', review['outputs'])
            self.assertEqual(len(review['approval']['result']['document']['recommended_practices']), 1)
            graph = _Harness(hub, planner, directory)
            final = await collect(graph.stream_resume(run, True))
            self.assertEqual(final['status'], 'completed')
            self.assertEqual(final['outputs']['dispatch']['result']['supplier_count'], len(selected))
