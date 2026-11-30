"""Premature outcome questions must reach the owning, approved input form."""
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from procurement_poc.dynamic_graph import OutcomeAssessment
from procurement_poc.procurement_research import ProcurementRequirementsResearcher, ProcurementSupplierResearcher, ProcurementRFPAuthor
from procurement_poc.registry import build_demo_hub
from support.research import ModelDouble, SearchDouble, brief_for, cases, generic_plan
from support.workflow import _Harness, _ModelDouble, _result


class OutcomeGateTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='outcome-gates-')
        self.addCleanup(self.temp.cleanup)
        env = patch.dict('os.environ', {'WORKFLOW_AGENT_MAX_RETRIES': '0',
                                     'PROCUREMENT_QUOTE_DB': str(Path(self.temp.name) / 'quotes.sqlite')})
        env.start(); self.addCleanup(env.stop)
        self.recorded = json.loads((Path(__file__).parent / 'fixtures/trace_6d3b709d.json').read_text())['assessment']

    async def collect(self, stream):
        return _result([event async for event in stream])

    def make_graph(self, case, assessment, *, old_catalog=False):
        hub = build_demo_hub()
        model = ModelDouble(brief_for(case))
        search = SearchDouble()
        for key, runtime in [('procurement_requirements_researcher', ProcurementRequirementsResearcher),
                             ('procurement_supplier_researcher', ProcurementSupplierResearcher),
                             ('procurement_rfp_author', ProcurementRFPAuthor)]:
            registration = hub._registrations[key]
            spec = registration.spec
            if old_catalog and key == 'procurement_supplier_researcher':
                gate = dict(spec.input_gate_schema)
                gate.pop('clarification_topics', None)
                spec = replace(spec, input_gate_schema=gate)
            hub._registrations[key] = replace(registration, spec=spec, runtime=runtime(model, search))
        planner = _ModelDouble([generic_plan()], [assessment] + [
            OutcomeAssessment(decision='complete', reason='Check remaining approvals') for _ in range(6)])
        return _Harness(hub, planner, self.temp.name), model

    async def confirm_requirements(self, graph, case, run):
        initial = await self.collect(graph.stream(case[0], run_id=run))
        self.assertEqual(initial['status'], 'awaiting_plan_approval')
        form = await self.collect(graph.stream_resume(run, True))
        self.assertEqual(form['approval']['input_key'], 'procurement_brief')
        values = deepcopy(form['approval']['proposed_value'])
        values['specifications'].update(case[3])
        return values

    async def test_recorded_question_reaches_supplier_choices_then_restored_rfp_approval(self):
        for index, case in enumerate(cases()):
            with self.subTest(category=case[1]):
                graph, model = self.make_graph(case, OutcomeAssessment.model_validate(self.recorded))
                run = f'gate-{index}'
                values = await self.confirm_requirements(graph, case, run)
                events = [e async for e in graph.stream_resume(run, {'approved': True, 'context_patch': {'procurement_brief': values}})]
                choices = _result(events)
                self.assertEqual(choices['approval']['input_key'], 'procurement_recipients')
                self.assertTrue(any(e.get('event') == 'outcome_clarification_delegated_to_gate' for e in events))
                self.assertNotIn('rfp', choices['outputs'])
                request = next(e['request'] for e in events if e.get('event') == 'outcome_review_started')
                supplier_step = next(s for s in request['pending_steps'] if s['step_id'] == 'suppliers')
                self.assertTrue(supplier_step['dependency_ready'])
                self.assertEqual(supplier_step['input_gate']['input_key'], 'procurement_recipients')
                self.assertTrue(supplier_step['input_gate']['confirmation_required'])
                selected = choices['approval']['proposed_value']
                graph = _Harness(graph.hub, graph.model_double, self.temp.name)
                invalid = await self.collect(graph.stream_resume(run, {'approved': True, 'context_patch': {'procurement_recipients': []}}))
                self.assertEqual(invalid['status'], 'awaiting_external_input')
                rfp = await self.collect(graph.stream_resume(run, {'approved': True, 'context_patch': {'procurement_recipients': selected}}))
                self.assertEqual(rfp['status'], 'awaiting_agent_approval')
                self.assertEqual(rfp['outputs']['rfp']['result']['document']['confirmed_requirements'], values)
                self.assertNotIn('dispatch', rfp['outputs'])
                final = await self.collect(graph.stream_resume(run, True))
                self.assertEqual(final['status'], 'completed')
                self.assertEqual(final['outputs']['dispatch']['result']['supplier_count'], len(selected))
                self.assertIn('No email', final['answer'])

    async def test_structured_gate_owner_works_with_legacy_pinned_catalog(self):
        case = cases()[0]
        assessment = OutcomeAssessment(decision='ask_user', reason='Waiting for the next form',
                                       question='Which organizations should receive the document?', input_gate_step_id='suppliers')
        graph, _ = self.make_graph(case, assessment, old_catalog=True)
        values = await self.confirm_requirements(graph, case, 'legacy')
        graph = _Harness(graph.hub, graph.model_double, self.temp.name)
        result = await self.collect(graph.stream_resume('legacy', {'approved': True, 'context_patch': {'procurement_brief': values}}))
        self.assertEqual(result['approval']['input_key'], 'procurement_recipients')

    async def test_unrelated_question_stays_open_and_safety_barriers_reject_delegation(self):
        case = cases()[0]
        unrelated = OutcomeAssessment(decision='ask_user', reason='Conflicting evidence', question='Which conflicting temperature range is correct?')
        graph, _ = self.make_graph(case, unrelated)
        values = await self.confirm_requirements(graph, case, 'blocked')
        result = await self.collect(graph.stream_resume('blocked', {'approved': True, 'context_patch': {'procurement_brief': values}}))
        self.assertEqual(result['status'], 'awaiting_clarification')
        self.assertEqual(result['approval']['question'], unrelated.question)
        self.assertNotIn('suppliers', result['outputs'])
        async with AsyncSqliteSaver.from_conn_string(graph.checkpoint_path) as saver:
            state = dict((await graph._build(saver).aget_state(graph._run_config('blocked'))).values)
        recorded = OutcomeAssessment.model_validate(self.recorded)
        self.assertEqual(graph._pending_clarification_gate_steps(state, recorded), ['suppliers'])
        for update in ({'input_gate_step_id': 'invented'}, {'input_gate_step_id': 'rfp'},
                       {'input_gate_step_id': 'requirements'}, {'step_ids_to_revisit': ['requirements']}):
            with self.subTest(update=update):
                self.assertEqual(graph._pending_clarification_gate_steps(state, recorded.model_copy(update=update)), [])
        self.assertEqual(graph._pending_clarification_gate_steps({**state, 'plan_approved': False}, recorded), [])
        waiting = deepcopy(state)
        next(s for s in waiting['approved_plan'] if s['step_id'] == 'suppliers')['depends_on'].append('rfp')
        self.assertEqual(graph._pending_clarification_gate_steps(waiting, recorded), [])
        for method, value in [('_failed_step_ids', {'requirements'}), ('_blocked_step_ids', {'requirements'}),
                              ('_workflow_control_requests', [{'reason': 'Evidence needs the buyer'}]),
                              ('_has_pending_human_gate', True),
                              ('_unapproved_input_reason', 'Missing approval')]:
            with self.subTest(barrier=method), patch.object(graph, method, return_value=value):
                self.assertEqual(graph._pending_clarification_gate_steps(state, recorded), [])

    async def test_saved_premature_question_can_resume_without_inventing_a_supplier_selection(self):
        case = cases()[0]
        graph, _ = self.make_graph(case, OutcomeAssessment.model_validate(self.recorded), old_catalog=True)
        values = await self.confirm_requirements(graph, case, 'saved-question')
        paused = await self.collect(graph.stream_resume('saved-question', {'approved': True, 'context_patch': {'procurement_brief': values}}))
        self.assertEqual(paused['status'], 'awaiting_clarification')
        self.assertEqual(paused['approval']['question'], self.recorded['question'])
        planner = _ModelDouble([generic_plan()], [OutcomeAssessment(decision='continue', reason='Run supplier research first')])
        graph = _Harness(graph.hub, planner, self.temp.name)
        result = await self.collect(graph.stream_resume('saved-question', {
            'approved': True, 'clarification_response': 'Find potential suppliers and show me the options to choose from.'}))
        if result['status'] == 'awaiting_plan_approval':
            result = await self.collect(graph.stream_resume('saved-question', True))
        self.assertEqual(result['approval']['input_key'], 'procurement_recipients')
        self.assertEqual(result['outputs']['requirements'], paused['outputs']['requirements'])
        self.assertNotIn('rfp', result['outputs'])
