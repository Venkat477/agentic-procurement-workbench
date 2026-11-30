"""Regressions from live run 10a72aea, with real fixtures and isolated stores."""
from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from procurement_poc.dynamic_graph import DynamicWorkflowGraph, OutcomeAssessment, WorkflowPlan
from procurement_poc.procurement_contracts import CPU_REQUIREMENT_SCHEMA, SUPPLIER_HISTORY_INPUT
from procurement_poc.registry import build_demo_hub
from procurement_poc.tools import _technical_requirement_findings
from procurement_poc.workflow.evidence import WorkflowEvidence
from support.workflow import _Harness, _ModelDouble, _result, _trace_names
from test_sourcing_completion import completion_tail


class TraceRegressionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="procurement-trace-regression-")
        self.addCleanup(self.temp.cleanup)
        env = patch.dict("os.environ", {"PROCUREMENT_QUOTE_DB": str(Path(self.temp.name) / "quotes.sqlite")})
        env.start()
        self.addCleanup(env.stop)
        self.fixture = json.loads((Path(__file__).parent / "fixtures/trace_10a72aea.json").read_text())

    async def collect(self, stream):
        return [event async for event in stream]

    def plans(self):
        original = WorkflowPlan.model_validate(self.fixture["initial_plan"])
        corrected = original.model_copy(deep=True)
        evaluation = next(step for step in corrected.steps if step.agent_id == "compliance_tco_evaluator")
        next(binding for binding in evaluation.inputs if binding.name == "supplier_history").reference = "steps.discover.result.suppliers"
        tail = completion_tail(corrected, "confirm_requirements", "award_recommendation")
        original.steps.extend(tail.model_copy(deep=True).steps)
        corrected.steps.extend(tail.steps)
        return original, corrected

    async def test_recorded_wrong_history_binding_is_repaired_before_approval(self):
        bad, good = self.plans()
        hub = build_demo_hub()
        graph = _Harness(hub, _ModelDouble([bad, good]), self.temp.name)
        events = await self.collect(graph.stream(self.fixture["request"], run_id="recorded-plan"))
        self.assertEqual(_result(events)["status"], "awaiting_plan_approval")
        self.assertIn("planner_validation_retry", _trace_names(events))
        failure = next(event for event in events if event.get("event") == "planner_validation_retry")
        self.assertIn("on_time_delivery_rate", failure["error_message"])
        self.assertNotIn("agent_started", _trace_names(events))
        step = next(step for step in _result(events)["plan"] if step["agent_id"] == "compliance_tco_evaluator")
        self.assertEqual(step["inputs"]["supplier_history"], {"$ref": "steps.discover.result.suppliers"})
        # Missing fields mean an invalid contract; explicit nulls mean genuinely
        # unmeasured history and remain valid evidence for an unranked result.
        record = {"vendor_id": "V", "name": "Vendor", "transaction_count": 0,
                  "on_time_delivery_rate": None, "defect_rate": None, "quote_response_rate": None}
        graph._validate_json_schema_value([record], SUPPLIER_HISTORY_INPUT, "history")
        with self.assertRaisesRegex(ValueError, "defect_rate"):
            graph._validate_json_schema_value([{key: value for key, value in record.items() if key != "defect_rate"}], SUPPLIER_HISTORY_INPUT, "history")

    async def test_cpu_units_are_required_and_model_digits_do_not_match(self):
        for value in ("4", "8", " 16 ", "4.0", "-4", "+8"):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "units"):
                DynamicWorkflowGraph._validate_json_schema_value(value, CPU_REQUIREMENT_SCHEMA, "cpu")
        required = self.fixture["confirmed_inputs"][-1]
        for model in ("16-core Intel Xeon W3-2435", "16-core AMD Ryzen 9 PRO 7945HS", "16-core Intel Core Ultra 9"):
            bid = {"machine_profile": "standard developer", "cpu_model": model, "operating_system": "Ubuntu", "gpu_model": "NVIDIA dedicated GPU"}
            self.assertTrue(any("ambiguous" in reason for reason in _technical_requirement_findings(required, bid)))
            self.assertEqual(_technical_requirement_findings({**required, "cpu_requirement": "8 cores"}, bid), [])

    async def test_compaction_keeps_control_contract_exact_and_does_not_fabricate_nulls(self):
        payload = {
            "buyer_request": self.fixture["request"], "buyer_context": {"confirmed_requirements": self.fixture["confirmed_inputs"][-1]},
            "end_goal": "Find qualified suppliers", "completion_criteria": ["Meet confirmed requirements"],
            "approved_plan": [{"step_id": "evaluate", "agent_id": "evaluation"}],
            "pending_steps": [{"step_id": "evaluate"}], "failed_step_ids": [], "blocked_step_ids": [],
            "workflow_control_requests": [{"step_id": "award", "status": "needs_buyer_input", "question": "Resolve a quote gap?"}],
            "completed_step_results": {"extract": {"result": [{"vendor": f"Vendor {i}", "price": 1000,
                "citation": f"quote-{i}", "verbatim_quote": "supplier document " * 5000} for i in range(15)]}},
            "prior_outcome_assessment": {"reason": "old reviewer text " * 5000},
        }
        before = copy.deepcopy(payload)
        bounded, original_size, bounded_size = WorkflowEvidence._bound_model_payload(payload)
        for key in set(payload) - {"completed_step_results", "prior_outcome_assessment"}:
            self.assertEqual(bounded[key], payload[key], key)
        self.assertEqual(payload, before)
        self.assertLess(bounded_size, 24001)
        self.assertLess(bounded_size, original_size / 5)
        self.assertNotIn("verbatim_quote\": \"supplier", json.dumps(bounded))
        huge = {"buyer_context": {"essential": "x" * 100_000}, "end_goal": "Keep context"}
        with self.assertRaisesRegex(ValueError, "No confirmed values were discarded"):
            WorkflowEvidence._bound_model_payload(huge)

    async def test_real_revision_reuses_quotes_and_preserves_confirmed_prompt_values(self):
        bad, good = self.plans()
        revised = good.model_copy(deep=True)
        # As in the recorded run, the model repeats the original graph. The
        # runtime must reuse still-current producers instead of executing them.
        model = _ModelDouble([bad, good, revised], [OutcomeAssessment(decision="complete", reason="Check all evidence.") for _ in range(12)])
        hub = build_demo_hub()
        calls = []
        invoke = hub.invoke_versioned
        async def recorded(agent_id, *args):
            calls.append(agent_id)
            return await invoke(agent_id, *args)
        hub.invoke_versioned = recorded
        graph = _Harness(hub, model, self.temp.name)
        await self.collect(graph.stream(self.fixture["request"], run_id="revision"))
        form = _result(await self.collect(graph.stream_resume("revision", True)))
        self.assertEqual(form["status"], "awaiting_external_input")
        ambiguous = self.fixture["confirmed_inputs"][0]
        form = _result(await self.collect(graph.stream_resume("revision", {
            "approved": True, "context_patch": {"confirmed_requirements": ambiguous}})))
        self.assertIn("units", form["approval"]["validation_error"])
        self.assertEqual(calls, ["sop_requirements_analyst"])
        no_match = {**ambiguous, "cpu_requirement": "8 cores", "minimum_ram_gb": 512}
        result = _result(await self.collect(graph.stream_resume("revision", {
            "approved": True, "context_patch": {"confirmed_requirements": no_match}})))
        self.assertEqual(result["status"], "awaiting_clarification")
        quote_ids = [bid["record_id"] for bid in result["outputs"]["extract_quotes"]["result"]]
        planner_calls = len([kind for kind, _ in model.calls if kind is WorkflowPlan])
        revision = _result(await self.collect(graph.stream_resume("revision", {
            "approved": True, "clarification_response": self.fixture["revision_message"]})))
        self.assertEqual(revision["status"], "awaiting_external_input")
        self.assertTrue(revision["approval"]["revision"])
        self.assertEqual(len([kind for kind, _ in model.calls if kind is WorkflowPlan]), planner_calls)
        graph = _Harness(hub, model, self.temp.name)
        confirmed = {**no_match, "minimum_ram_gb": 32}
        events = await self.collect(graph.stream_resume("revision", {
            "approved": True, "context_patch": {"confirmed_requirements": confirmed}}))
        replanned = _result(events)
        self.assertEqual(replanned["status"], "awaiting_plan_approval")
        self.assertIn("completed_steps_reused", _trace_names(events))
        invalidation = next(event for event in events if event.get("event") == "workflow_replan_prepared")
        self.assertEqual(set(invalidation["invalidated_step_ids"]), {"evaluate_compliance_tco", "award_recommendation", "final_rfp", "distribute_rfp"})
        self.assertEqual([bid["record_id"] for bid in replanned["outputs"]["extract_quotes"]["result"]], quote_ids)
        ranked = _result(await self.collect(graph.stream_resume("revision", True)))
        self.assertEqual(ranked["status"], "awaiting_agent_approval")
        self.assertEqual(ranked["outputs"]["award_recommendation"]["result"]["qualified_count"], 1)
        self.assertEqual(calls.count("vendor_discovery_history_analyst"), 1)
        self.assertEqual(calls.count("vendor_quote_file_extractor"), 15)
        self.assertEqual(calls.count("compliance_tco_evaluator"), 2)
        rfp = _result(await self.collect(graph.stream_resume("revision", True)))
        self.assertEqual(rfp["approval"]["step_id"], "final_rfp")
        final = _result(await self.collect(graph.stream_resume("revision", True)))
        self.assertEqual(final["status"], "completed")
        for kind, messages in model.calls:
            if kind is OutcomeAssessment:
                prompt = json.loads(messages[-1][1])
                self.assertIn(prompt["buyer_context"]["confirmed_requirements"]["minimum_ram_gb"], (512, 32))
                self.assertEqual(prompt["buyer_context"]["confirmed_requirements"]["cpu_requirement"], "8 cores")
                results = prompt["completed_step_results"]
                results = results.get("fields", results)
                step_view = results["confirm_requirements"]
                step_view = step_view.get("fields", step_view)
                gate = step_view["result"]
                gate = gate.get("fields", gate)
                self.assertTrue(gate["buyer_confirmed"])
                self.assertNotIn("missing_requirements", gate)
                self.assertNotIn("proposed_requirements", gate)
                self.assertLess(len(messages[-1][1]), 24001)

    async def test_catalog_dependencies_keep_discovery_only_for_unrelated_edits(self):
        hub = build_demo_hub()
        graph = _Harness(hub, _ModelDouble([]), self.temp.name)
        _, plan = self.plans()
        catalog = await hub.catalog()
        steps = graph._validate_plan(plan.steps, catalog, request=self.fixture["request"])
        original = {**self.fixture["confirmed_inputs"][-1], "cpu_requirement": "8 cores"}
        state = {"plan": steps, "context": {"confirmed_requirements": original}}
        for field, value, discovery_changes in (("minimum_ram_gb", 64, False), ("cpu_requirement", "16 cores", False),
                                                ("locations", ["Chennai"], True), ("category", "Software", True)):
            with self.subTest(field=field):
                changed = graph._input_revision_consumers(state, "confirm_requirements", "confirmed_requirements", {**original, field: value})
                self.assertEqual("discover" in changed, discovery_changes)
                self.assertIn("evaluate_compliance_tco", changed)
