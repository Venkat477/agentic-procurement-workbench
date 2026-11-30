"""Public evidence gaps belong to research; supplier documents belong in the RFP."""
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from langchain_core.utils.function_calling import convert_to_openai_function

from procurement_poc.procurement_research import ProcurementRFPAuthor, ProcurementRequirementsResearcher, ProcurementSupplierResearcher
from procurement_poc.research_contracts import ResearchedRFP, ResearchPlan
from procurement_poc.rfp_evidence import assess_rfp_evidence
from procurement_poc.registry import build_demo_hub
from support.research import ModelDouble, SearchDouble, SOURCE, cases, brief_for, generic_plan
from support.workflow import _Harness, _ModelDouble, _result, OutcomeAssessment


def recorded():
    return json.loads((Path(__file__).parent / 'fixtures/trace_91491fa2.json').read_text())


class GapSearch:
    def __init__(self):
        self.grouped = []
        self.focused = []

    async def search_many(self, queries):
        self.grouped.append(queries)
        fixture = recorded()
        return [{'query': 'Recorded sources', 'sources': [*fixture['inputs']['brief']['research_sources'],
            *(s for r in fixture['research'] for s in r['sources']), deepcopy(SOURCE)]}]

    async def search(self, query):
        self.focused.append(query)
        return {'query': query, 'sources': [{**SOURCE, 'source_id': 'web_recovery',
            'excerpt': 'Synthetic test evidence for the scoped solicitation conditions. Supplier verification remains pending.'}]}


class GapModel(ModelDouble):
    def __init__(self, *, resolve=True):
        super().__init__(brief_for(cases()[0]), draft=recorded()['draft'])
        self.resolve = resolve

    async def call(self, schema, instruction, payload, spans):
        value = await super().call(schema, instruction, payload, spans)
        if schema is ResearchPlan and payload['purpose'] == 'RFP evidence gaps':
            return value.model_copy(update={'queries': [type(value.queries[0])(
                query=f'Official test applicability evidence for gap {index}', purpose='compliance') for index in (1, 2)]})
        if schema is ResearchedRFP and payload.get('research_gaps') and self.resolve:
            for obligation in value.obligations:
                if obligation.verification == 'needs_review':
                    obligation.verification = 'sourced_requirement'
                    obligation.source_ids = ['web_recovery']
            if payload.get('validation_feedback'):
                for section in value.sections:
                    section.text = section.text.replace('within 24 hours', 'in less than 24 hours')
            value.compliance_assessment = 'Synthetic sourced solicitation conditions; suppliers must submit their own evidence with proposals.'
        return value


class RFPResearchRecoveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_recorded_gaps_get_one_focused_research_pass_and_never_ask_buyer_for_supplier_documents(self):
        fixture = recorded(); original = deepcopy(fixture['inputs'])
        for resolve in (True, False):
            with self.subTest(resolve=resolve):
                search, model = GapSearch(), GapModel(resolve=resolve)
                result = (await ProcurementRFPAuthor(model, search).run(fixture['inputs']))['__agent_result__']
                self.assertEqual(len(search.grouped), 1)
                self.assertEqual(len(search.focused), 2)
                self.assertEqual(sum(schema is ResearchedRFP for schema, _ in model.calls), 3 if resolve else 2)
                followup = next(p for schema, p in model.calls if schema is ResearchPlan and p['purpose'] == 'RFP evidence gaps')
                self.assertEqual(len(followup['context']['research_gaps']), 2)
                self.assertEqual(fixture['inputs'], original)
                if resolve:
                    self.assertTrue(result['requires_buyer_approval'])
                    self.assertEqual(result['document']['confirmed_requirements'], original['brief'])
                    self.assertNotIn('within 24 hours', json.dumps(result['document']['sections']))
                    self.assertIn('suppliers must submit', result['document']['compliance_assessment'])
                else:
                    self.assertEqual(result['__execution_status__'], 'failed')
                    self.assertTrue(result['requires_buyer_retry'])
                    self.assertFalse(result['requires_buyer_approval'])
                    self.assertEqual(result['document'], {})
                    self.assertIsNone(result['workflow_control'])
                    self.assertEqual(len(result['invitation_shortlist']), len(original['recipients']))
                    self.assertIn('You do not need to provide supplier', result['reason'])
                    self.assertNotIn('Distributors must', result['reason'])
                    self.assertEqual(len(result['research_gaps']), 2)

    async def test_real_buyer_scope_question_is_explicit_and_does_not_repeat_public_research(self):
        schema = convert_to_openai_function(ResearchedRFP, strict=True)['parameters']
        self.assertIn('buyer_questions', schema['required'])
        self.assertNotIn('default', schema['properties']['buyer_questions'])
        self.assertFalse(schema['properties']['buyer_questions']['items']['additionalProperties'])
        fixture = recorded(); search = GapSearch(); model = GapModel()
        question = {'field_id': 'cross_border', 'issue': 'missing',
                    'question': 'Will any shipment cross a national border?',
                    'reason': 'The confirmed sites do not establish whether cross-border transport is included.'}
        model.draft['buyer_questions'] = [question]
        result = (await ProcurementRFPAuthor(model, search).run(fixture['inputs']))['__agent_result__']
        self.assertEqual(search.focused, [])
        self.assertFalse(result['requires_buyer_approval'])
        self.assertNotIn('__execution_status__', result)
        self.assertEqual(result['workflow_control']['question'], 'Please confirm the following scope details: ' + question['question'])
        draft = ResearchedRFP.model_validate(model.draft)
        draft.buyer_questions[0].field_id = 'temperature'
        with self.assertRaisesRegex(ValueError, 'already confirmed'):
            assess_rfp_evidence(draft, fixture['inputs']['brief'], {})

    async def test_recovery_cannot_turn_citation_only_text_or_a_completion_flag_into_evidence(self):
        fixture = recorded(); model = GapModel()
        class EmptySearch(GapSearch):
            async def search(self, query):
                result = await super().search(query)
                result['sources'][0]['excerpt'] = ''
                return result
        result = (await ProcurementRFPAuthor(model, EmptySearch()).run(fixture['inputs']))['__agent_result__']
        self.assertEqual(result['__execution_status__'], 'failed')
        self.assertFalse(result['requires_buyer_approval'])
        self.assertEqual(len(result['research_gaps']), 2)

    async def test_saved_research_failure_retries_only_rfp_and_still_requires_final_approval(self):
        await self.retry_journey(legacy=False)

    async def test_saved_legacy_question_can_research_again_without_changing_buyer_requirements(self):
        await self.retry_journey(legacy=True)

    async def retry_journey(self, *, legacy):
        case = cases()[0]; model = GapModel(resolve=False); search = GapSearch()
        class RestoredAuthor(ProcurementRFPAuthor):
            async def run(self, inputs):
                response = await super().run(inputs)
                if legacy and not model.resolve:
                    result = response['__agent_result__']
                    for key in ('__execution_status__', 'requires_buyer_retry', 'error_type', 'error_message'):
                        result.pop(key, None)
                    result['reason'] = 'Please resolve these details before the RFP can be approved: ' + '; '.join(result['research_gaps'])
                    result['workflow_control'] = {'status': 'needs_buyer_input', 'reason': result['reason'],
                        'question': result['reason'], 'resolvable_by_agent_ids': [], 'resolves_step_ids': [],
                        'may_be_resolved_by_approval': False}
                return response
        with tempfile.TemporaryDirectory(prefix='rfp-gap-recovery-') as directory, patch.dict('os.environ', {'PROCUREMENT_QUOTE_DB': str(Path(directory)/'quotes.sqlite')}):
            hub = build_demo_hub()
            base = ModelDouble(brief_for(case))
            for key, runtime in [('procurement_requirements_researcher', ProcurementRequirementsResearcher(base, SearchDouble())),
                                 ('procurement_supplier_researcher', ProcurementSupplierResearcher(base, SearchDouble())),
                                 ('procurement_rfp_author', RestoredAuthor(model, search))]:
                hub._registrations[key] = replace(hub._registrations[key], runtime=runtime)
            revised = generic_plan()
            if legacy:
                revised = revised.model_copy(update={'revisit_step_ids': ['rfp']})
            planner = _ModelDouble([generic_plan(), revised],
                [OutcomeAssessment(decision='complete', reason='Premature') for _ in range(10)])
            graph = _Harness(hub, planner, directory); run = 'research-gap'
            trace = []
            async def collect(stream):
                events = [e async for e in stream]
                trace.extend(events)
                return _result(events)
            await collect(graph.stream(case[0], run_id=run))
            form = await collect(graph.stream_resume(run, True))
            values = form['approval']['proposed_value']; values['specifications'].update(case[3])
            # The author receives the recorded unresolved clauses in its model
            # output and search sources; confirmed form values remain untouched.
            recipients = await collect(graph.stream_resume(run, {'approved': True, 'context_patch': {'procurement_brief': values}}))
            selected = recipients['approval']['proposed_value']
            failed = await collect(graph.stream_resume(run, {'approved': True, 'context_patch': {'procurement_recipients': selected}}))
            self.assertEqual(failed['status'], 'awaiting_clarification')
            self.assertEqual(failed['approval']['origin'], 'outcome' if legacy else 'agent_failure')
            self.assertEqual(failed['approval']['can_retry_agent'], not legacy)
            if not legacy:
                self.assertIn('could not verify which compliance conditions apply', failed['approval']['question'])
                self.assertIn('You do not need to provide supplier', failed['approval']['question'])
                self.assertNotIn('technical problem', failed['outcome_assessment']['reason'])
                failed_events = [e for e in trace if e.get('event') == 'agent_failed' and e.get('step_id') == 'rfp']
                self.assertEqual(len(failed_events), 1)
                self.assertEqual(failed_events[0]['error_type'], 'ResearchEvidenceIncomplete')
                self.assertIn('invitation_shortlist', failed_events[0]['response'])
                self.assertFalse(any(e.get('event') == 'agent_completed' and e.get('step_id') == 'rfp' for e in trace))
            self.assertNotIn('dispatch', failed['outputs'])
            base_calls = len(base.calls)
            model.resolve = True
            graph = _Harness(hub, planner, directory)
            decision = ({'approved': True, 'clarification_response': 'Retry the RFP research using my saved requirements and selected suppliers.'}
                        if legacy else {'approved': True, 'retry_agent': True})
            review = await collect(graph.stream_resume(run, decision))
            self.assertEqual(review['status'], 'awaiting_plan_approval')
            ready = await collect(graph.stream_resume(run, True))
            self.assertEqual(ready['status'], 'awaiting_agent_approval')
            self.assertEqual(len(base.calls), base_calls)
            self.assertEqual(ready['approval']['result']['document']['confirmed_requirements'], values)
            graph = _Harness(hub, planner, directory)
            final = await collect(graph.stream_resume(run, True))
            self.assertEqual(final['status'], 'completed')
            self.assertEqual(final['outputs']['dispatch']['result']['supplier_count'], len(selected))
