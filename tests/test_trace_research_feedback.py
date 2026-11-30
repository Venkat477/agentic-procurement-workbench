"""Trace 34433588: repair source references and explain unresolved evidence precisely."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from procurement_poc.model_runtime import ResearchOutputError
from procurement_poc.procurement_research import ProcurementRFPAuthor, ProcurementSupplierResearcher
from procurement_poc.research_contracts import ResearchPlan, ResearchedRFP, SupplierResearch
from procurement_poc.research_evidence import source_catalog
from procurement_poc.rfp_evidence import assess_rfp_evidence, research_feedback
from procurement_poc.workflow.state import WorkflowState
from support.research import ModelDouble, SOURCE, brief_for, cases


def recorded():
    return json.loads((Path(__file__).parent / 'fixtures/trace_34433588.json').read_text())


class RecordedSearch:
    def __init__(self, research):
        self.research = research
        self.calls = []

    async def search(self, query):
        self.calls.append(query)
        return {'query': query, 'sources': list(source_catalog(self.research).values())}


class TraceResearchFeedbackTests(unittest.IsolatedAsyncioTestCase):
    async def test_supplier_source_typo_repairs_once_without_repeating_search(self):
        fixture = recorded()
        for repair in (True, False):
            with self.subTest(repair=repair):
                class SupplierModel(ModelDouble):
                    async def call(self, schema, instruction, payload, spans):
                        answer = await super().call(schema, instruction, payload, spans)
                        if schema is SupplierResearch and payload.get('validation_feedback') and repair:
                            answer.candidates[2].website_source_id = 'web_d0c79d73c5b0'
                        return answer
                model = SupplierModel(brief_for(cases()[0]), suppliers=fixture['supplier_draft'])
                search = RecordedSearch(fixture['supplier_research'])
                agent = ProcurementSupplierResearcher(model, search)
                if repair:
                    result = (await agent.run(fixture['inputs']))['__agent_result__']
                    self.assertEqual(len(result['candidates']), 3)
                    self.assertEqual(result['candidates'][2]['website_source_id'], 'web_d0c79d73c5b0')
                    self.assertTrue(all(c['qualification_status'] == 'not_verified' for c in result['candidates']))
                else:
                    with self.assertRaises(ResearchOutputError) as caught:
                        await agent.run(fixture['inputs'])
                    self.assertTrue(caught.exception.requires_buyer_retry)
                self.assertEqual(len(search.calls), 1)
                drafts = [p for schema, p in model.calls if schema is SupplierResearch]
                self.assertEqual(len(drafts), 2)
                self.assertIn('GNH India', drafts[1]['validation_feedback'])
                self.assertIn('web_d0c79d73c5d0', drafts[1]['validation_feedback'])
                self.assertIn('web_d0c79d73c5b0', drafts[1]['allowed_supplier_source_ids'])

    def test_recorded_completion_claim_cannot_override_missing_text_and_feedback_identifies_citations(self):
        fixture = recorded(); brief = fixture['inputs']['brief']
        sources = source_catalog(fixture['research'], previous_sources=brief['research_sources'])
        original = deepcopy((brief, sources))
        for key in ('initial_draft', 'followup_draft'):
            draft = ResearchedRFP.model_validate(fixture[key])
            assessment = assess_rfp_evidence(draft, brief, sources)
            feedback = research_feedback(draft, brief, sources, assessment)
            self.assertFalse(assessment.ready)
            self.assertTrue(feedback['completion_claim_conflicts'])
            self.assertEqual(len(feedback['requirements']), 2)
            gaps = {g['source_id'] for r in feedback['requirements'] for g in r['source_gaps']}
            self.assertIn('web_f4db3a138a90', gaps)
            self.assertIn('web_97a4610ff9ca', gaps)
            self.assertTrue(all('changing verification alone' in r['required_action'] for r in feedback['requirements']))
        self.assertEqual((brief, sources), original)

    async def test_focused_research_and_redraft_receive_actionable_feedback_without_weakening_gate(self):
        fixture = recorded()
        for resolve in (False, True):
            with self.subTest(resolve=resolve):
                class FeedbackModel(ModelDouble):
                    async def call(self, schema, instruction, payload, spans):
                        answer = await super().call(schema, instruction, payload, spans)
                        if schema is ResearchedRFP and payload.get('evidence_review') and resolve:
                            # Controlled test evidence, not a finding about real legal applicability.
                            for obligation in answer.obligations:
                                if obligation.kind == 'legal_requirement':
                                    obligation.source_ids = ['web_test']
                                    obligation.verification = 'sourced_requirement'
                        return answer
                model = FeedbackModel(brief_for(cases()[0]), draft=fixture['followup_draft'])
                search = RecordedSearch([*fixture['research'], {'sources': [SOURCE]}])
                original = deepcopy(fixture['inputs'])
                result = (await ProcurementRFPAuthor(model, search).run(fixture['inputs']))['__agent_result__']
                self.assertEqual(fixture['inputs'], original)
                self.assertEqual(len(search.calls), 2)
                plans = [p for schema, p in model.calls if schema is ResearchPlan]
                drafts = [p for schema, p in model.calls if schema is ResearchedRFP]
                self.assertEqual(len(drafts), 2)
                self.assertEqual(plans[1]['context']['evidence_review'], drafts[1]['evidence_review'])
                self.assertEqual(len(drafts[1]['evidence_review']['requirements']), 2)
                self.assertEqual(result['requires_buyer_approval'], resolve)
                if resolve:
                    self.assertEqual(result['document']['confirmed_requirements'], original['brief'])
                    self.assertEqual(result['status'], 'awaiting_buyer_approval')
                else:
                    self.assertEqual(result['__execution_status__'], 'failed')
                    self.assertTrue(result['requires_buyer_retry'])
                    self.assertEqual(result['document'], {})
                    self.assertTrue(result['research_feedback']['completion_claim_conflicts'])

    def test_recovery_copy_uses_only_current_catalog_declared_buyer_reasons(self):
        class State(WorkflowState):
            @classmethod
            def _current_outputs(cls, state):
                return {k: v for k, v in state['outputs'].items() if k != 'stale'}
        result = {'__execution_status__': 'failed', 'requires_buyer_retry': True,
                  'reason': 'Research evidence is incomplete. Retry research with saved details or stop.',
                  'error_message': 'Raw internal exception must not be displayed'}
        state = {'plan': [{'step_id': key, 'agent': {'output_schema': {'properties': props}}}
                         for key, props in [('rfp', {'reason': {'type': 'string'}}), ('raw', {}),
                                            ('stale', {'reason': {'type': 'string'}})]],
                 'outputs': {key: {'result': result} for key in ('rfp', 'raw', 'stale')}}
        workflow = State()
        self.assertEqual(workflow._buyer_retry_message(state, ['rfp']), result['reason'])
        self.assertEqual(workflow._buyer_retry_message(state, ['raw', 'stale']), '')
        state['outputs']['rfp'] = {'result': {'error_message': result['error_message']}}
        self.assertEqual(workflow._buyer_retry_message(state, ['rfp']), '')
