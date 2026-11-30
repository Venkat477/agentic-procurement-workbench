"""GPU intent, form validation and recovery from trace f41f8aea."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from procurement_poc.agents import AwardAdvisor
from procurement_poc.dynamic_graph import DynamicWorkflowGraph, OutcomeAssessment, WorkflowPlan
from procurement_poc.procurement_gpu import GPU_REQUIREMENT_SCHEMA, gpu_check
from procurement_poc.registry import build_demo_hub
from procurement_poc.tools import DemoTools
from support.workflow import _Harness, _ModelDouble, _result


class GPURequirementTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='gpu-requirements-')
        self.addCleanup(self.temp.cleanup)
        env = patch.dict('os.environ', {'PROCUREMENT_QUOTE_DB': str(Path(self.temp.name) / 'quotes.sqlite')})
        env.start(); self.addCleanup(env.stop)
        self.fixture = json.loads((Path(__file__).parent / 'fixtures/trace_f41f8aea.json').read_text())

    async def collect(self, stream):
        return [event async for event in stream]

    def test_gpu_intent_keeps_optional_prohibited_required_and_unknown_distinct(self):
        cases = [
            ('GPU optional', None, 'pass'), ('not required', 'Integrated Intel Iris Xe', 'pass'),
            ('GPU optional', 'NVIDIA RTX dedicated', 'pass'),
            ('Dedicated GPU prohibited', 'Integrated Intel Iris Xe', 'pass'),
            ('Dedicated GPU prohibited', 'No dedicated GPU', 'pass'),
            ('Dedicated GPU prohibited', 'Without a dedicated GPU', 'pass'),
            ('Dedicated GPU prohibited', 'Integrated graphics only', 'pass'),
            ('Dedicated GPU prohibited', 'NVIDIA RTX dedicated', 'review'),
            ('Dedicated GPU prohibited', 'Integrated Intel Iris Xe and NVIDIA RTX 2000', 'review'),
            ('Dedicated GPU prohibited', 'unknown', 'review'), ('Dedicated GPU prohibited', None, 'review'),
            ('Dedicated GPU required', 'NVIDIA RTX dedicated', 'pass'),
            ('yes', 'NVIDIA RTX discrete', 'pass'), ('yes', 'Integrated Intel Iris Xe', 'review'),
            ('yes', 'NVIDIA', 'review'),
            ('required', 'Dedicated graphics optional', 'review'),
            ('required', 'No dedicated GPU', 'review'), ('required', 'Dedicated GPU unavailable', 'review'),
            ('required', 'Dedicated GPU pending confirmation', 'review'),
            ('required', 'unknown', 'review'), ('required', None, 'review'),
            ('NO', 'unknown', 'review'), ('NO', 'Integrated Intel Iris Xe', 'review'),
            ('NA', 'NVIDIA RTX dedicated', 'review'), ('N/A', None, 'review'),
            ('supplier to propose', 'NVIDIA RTX dedicated', 'review'),
            ('RTX 2000', 'NVIDIA RTX 2000 Ada dedicated', 'pass'),
            ('RTX 2000', 'NVIDIA RTX 20000', 'review'),
            ('RTX 2000', 'RTX 2000 optional', 'review'),
        ]
        for requested, quoted, status in cases:
            with self.subTest(requested=requested, quoted=quoted):
                self.assertEqual(gpu_check(requested, quoted)['status'], status)
        self.assertIn('does not verify', gpu_check('GPU optional', None)['detail'])

    def test_ambiguous_form_answers_are_rejected_before_evaluation(self):
        for value in ['NA', 'N/A', 'NO', 'none', 'not applicable', ' UNKNOWN ', 'tbd', 'n.a.', '-']:
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'optional, required, or prohibited'):
                DynamicWorkflowGraph._validate_json_schema_value(value, GPU_REQUIREMENT_SCHEMA, 'gpu_requirement')
        for value in ['GPU optional', 'Dedicated GPU required', 'Dedicated GPU prohibited', 'RTX 2000', 'supplier to propose', 'yes', 'not required']:
            DynamicWorkflowGraph._validate_json_schema_value(value, GPU_REQUIREMENT_SCHEMA, 'gpu_requirement')

    async def test_recorded_inputs_recover_without_changing_ram_cpu_os_or_evidence(self):
        tools = DemoTools()
        discovery = tools.search_vendor_history(self.fixture['request'], {'confirmed_requirements': self.fixture['confirmed_inputs'][0]})
        bids = [tools.extract_quote_file(file_id) for file_id in discovery['quote_file_ids']]
        for confirmed in self.fixture['confirmed_inputs']:
            evaluation = tools.score_bids(bids, confirmed, discovery['suppliers'])
            award = await AwardAdvisor().run({'evaluation': evaluation})
            self.assertEqual(evaluation['award_ready_count'], 0)
            self.assertIn('optional, required, or prohibited', award['workflow_control']['question'])
            self.assertLess(len(award['workflow_control']['reason']), 250)
        confirmed = {**self.fixture['confirmed_inputs'][-1], 'gpu_requirement': 'GPU optional'}
        evaluation = tools.score_bids(bids, confirmed, discovery['suppliers'])
        self.assertEqual([bid['vendor'] for bid in evaluation['ranked_bids']], ['Quasar Computing'])
        rows = {row['vendor']: row for row in evaluation['qualification_checklist']['rows']}
        self.assertEqual(evaluation['qualification_checklist']['ram_summary'], {'minimum_gb':32, 'pass':13, 'fail':1, 'review':1})
        self.assertEqual(rows['Aster Systems']['checks']['cpu_requirement']['status'], 'review')
        self.assertEqual(rows['Northstar Compute']['checks']['operating_system']['status'], 'review')
        self.assertEqual(rows['Alpine Systems']['checks']['operating_system']['status'], 'review')
        prohibited = tools.score_bids(bids, {**confirmed, 'gpu_requirement':'Dedicated GPU prohibited'}, discovery['suppliers'])
        self.assertEqual(prohibited['award_ready_count'], 0)
        award = await AwardAdvisor().run({'evaluation':prohibited})
        self.assertIn('Quasar Computing', award['workflow_control']['question'])
        self.assertIn('GPU requirement', award['workflow_control']['question'])
        self.assertIn('policy permits', award['workflow_control']['question'])

    async def test_recorded_plan_invalid_answer_revision_and_restore_finish_with_one_receipt(self):
        plan = WorkflowPlan.model_validate(self.fixture['plan'])
        revised = plan.model_copy(deep=True)
        revised.steps = revised.steps[3:]
        model = _ModelDouble([plan, revised], [OutcomeAssessment(decision='complete', reason='All done') for _ in range(16)])
        hub = build_demo_hub(); graph = _Harness(hub, model, self.temp.name)
        run = 'gpu-trace-recovery'
        initial = _result(await self.collect(graph.stream(self.fixture['request'], run_id=run)))
        self.assertEqual(initial['status'], 'awaiting_plan_approval')
        form = _result(await self.collect(graph.stream_resume(run, True)))
        invalid = {**form['approval']['proposed_value'], **self.fixture['confirmed_inputs'][-1]}
        rejected = _result(await self.collect(graph.stream_resume(run, {'approved':True, 'context_patch':{'confirmed_requirements':invalid}})))
        self.assertEqual(rejected['status'], 'awaiting_external_input')
        self.assertIn('optional, required, or prohibited', rejected['approval']['validation_error'])
        self.assertNotIn('discover_vendors', rejected['outputs'])
        prohibited = {**invalid, 'gpu_requirement':'Dedicated GPU prohibited'}
        events = await self.collect(graph.stream_resume(run, {'approved':True, 'context_patch':{'confirmed_requirements':prohibited}}))
        paused = _result(events)
        self.assertEqual(paused['status'], 'awaiting_clarification')
        self.assertIn('Quasar Computing', paused['approval']['question'])
        self.assertNotIn('prepare_final_rfp', paused['outputs'])
        form = _result(await self.collect(graph.stream_resume(run, {'approved':True, 'revise_input_step_id':'confirm_requirements'})))
        self.assertEqual(form['approval']['proposed_value']['gpu_requirement'], 'Dedicated GPU prohibited')
        optional = {**prohibited, 'gpu_requirement':'GPU optional'}
        reviewed = _result(await self.collect(graph.stream_resume(run, {'approved':True, 'context_patch':{'confirmed_requirements':optional}})))
        self.assertEqual(reviewed['status'], 'awaiting_plan_approval')
        rerun = await self.collect(graph.stream_resume(run, True))
        award = _result(rerun)
        self.assertEqual(award['approval']['result']['qualified_count'], 1)
        self.assertFalse(any(e.get('agent_id') in {'vendor_discovery_history_analyst','vendor_quote_file_extractor'} and e.get('event')=='agent_started' for e in rerun))
        rfp = _result(await self.collect(graph.stream_resume(run, True)))
        self.assertEqual(rfp['approval']['agent_id'], 'rfp_policy_architect')
        self.assertNotIn('distribute_rfp', rfp['outputs'])
        graph = _Harness(hub, model, self.temp.name)
        final = _result(await self.collect(graph.stream_resume(run, True)))
        self.assertEqual(final['status'], 'completed')
        self.assertEqual(len(final['outputs']['distribute_rfp']['result']['recipient_results']), 1)
        saved = final['outputs']['prepare_final_rfp']['result']['confirmed_requirements']
        self.assertEqual(saved, optional)
