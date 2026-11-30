"""Regressions from f2fa3036: stage truth, retained decision evidence and device type."""
from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from procurement_poc.dynamic_graph import FinalResponse, OutcomeAssessment, WorkflowPlan
from procurement_poc.procurement_reporting import shortlist_buyer_report, shortlist_decision_summary
from procurement_poc.procurement_requirements import evaluation_requirements, form_factor_findings
from procurement_poc.registry import build_demo_hub
from procurement_poc.workflow.evidence import WorkflowEvidence
from support.workflow import _Harness, _ModelDouble, _result, _trace_names


class ShortlistReportingTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="procurement-shortlist-")
        self.addCleanup(self.temp.cleanup)
        env = patch.dict("os.environ", {"PROCUREMENT_QUOTE_DB": str(Path(self.temp.name) / "quotes.sqlite")})
        env.start()
        self.addCleanup(env.stop)
        self.fixture = json.loads((Path(__file__).parent / "fixtures/trace_f2fa3036.json").read_text())
        self.hub = build_demo_hub()

    async def collect(self, stream):
        return [event async for event in stream]

    def plan(self):
        return WorkflowPlan.model_validate(self.fixture["initial_plan"])

    async def test_recorded_fanout_alias_is_bound_before_approval_without_model_repair(self):
        graph = _Harness(self.hub, _ModelDouble([self.plan()]), self.temp.name)
        events = await self.collect(graph.stream(self.fixture["request"] + "; shortlist only", run_id="alias"))
        result = _result(events)
        self.assertEqual(result["status"], "awaiting_plan_approval")
        extractor = next(s for s in result["plan"] if s["agent_id"] == "vendor_quote_file_extractor")
        self.assertEqual(extractor["for_each"], "$ref:steps.discover_vendors.result.quote_file_ids")
        self.assertNotIn("planner_validation_retry", _trace_names(events))
        self.assertNotIn("agent_started", _trace_names(events))
        self.assertEqual(len(graph.model_double.calls), 1)

    async def test_fanout_alias_does_not_guess_or_replace_real_context(self):
        graph = _Harness(self.hub, _ModelDouble([]), self.temp.name)
        catalog = await self.hub.catalog()
        def validate(plan, context=None):
            return graph._validate_plan(plan.steps, catalog, request=self.fixture["request"], context=context)
        with self.subTest("existing input"):
            result = validate(self.plan(), {"quote_file_ids": ["buyer-selected-file"]})
            self.assertEqual(result[2]["for_each"], "$ref:context.quote_file_ids")
        with self.subTest("empty input"), self.assertRaises(ValueError):
            validate(self.plan(), {"quote_file_ids": []})
        with self.subTest("unknown alias"), self.assertRaisesRegex(ValueError, "unavailable context"):
            plan = self.plan(); plan.steps[2].for_each = "context.other_quotes"
            validate(plan)
        with self.subTest("no dependency"), self.assertRaisesRegex(ValueError, "unavailable context"):
            plan = self.plan(); plan.steps[2].depends_on = []
            validate(plan)
        with self.subTest("multiple producers"), self.assertRaisesRegex(ValueError, "unavailable context"):
            plan = self.plan(); duplicate = plan.steps[1].model_copy(deep=True)
            duplicate.step_id = "second_discovery"; plan.steps.append(duplicate)
            plan.steps[2].depends_on.append(duplicate.step_id)
            validate(plan)

    async def test_recorded_shortlist_evidence_survives_large_payload_and_report_preserves_caveats(self):
        award = self.fixture["recorded_award"]
        summary = shortlist_decision_summary(award)
        payload = {
            "buyer_context": {"confirmed_requirements": self.fixture["confirmed_requirements"]},
            "decision_evidence": {"award": {"decision_summary": summary}},
            "agent_results": {"raw": "large supporting record " * 30000},
        }
        before = copy.deepcopy(payload)
        bounded, _, size = WorkflowEvidence._bound_model_payload(payload)
        self.assertEqual(bounded["decision_evidence"], payload["decision_evidence"])
        self.assertEqual(payload, before)
        self.assertLessEqual(size, 24000)
        report = shortlist_buyer_report(summary)
        for offer in award["shortlisted_suppliers"]:
            for field in ("vendor", "citation", "cpu_model", "operating_system", "gpu_model"):
                self.assertIn(offer[field], report)
            self.assertIn(f"{offer['tco_usd']:,.2f}", report)
            self.assertIn(str(offer["weighted_score"]), report)
        self.assertIn("synthetic", report)
        self.assertIn("3 quotes need technical review", report)
        self.assertIn("2 lack commercial data", report)
        self.assertIn("not a contract award", report)
        huge = {"decision_evidence": {"essential": "x" * 100001}}
        with self.assertRaises(ValueError):
            WorkflowEvidence._bound_model_payload(huge)

    async def test_laptop_requirement_is_separate_from_profile_and_cannot_be_cleared_by_model_digits(self):
        original = self.fixture["confirmed_requirements"]
        confirmed = evaluation_requirements(original, self.fixture["request"])
        self.assertEqual(confirmed["form_factor"], "laptop")
        self.assertNotIn("form_factor", original)
        for description in ("Standard developer workstation", "Standard developer", "desktop workstation", "not a laptop"):
            self.assertTrue(form_factor_findings(confirmed, {"machine_profile": description}), description)
        for description in ("Standard developer laptop", "Developer notebook", "Standard mobile workstation"):
            self.assertEqual(form_factor_findings(confirmed, {"machine_profile": description}), [], description)
        # Explicit buyer corrections take precedence; unknown proposals still
        # require technical review and never become automatic qualification.
        changed = evaluation_requirements({**original, "form_factor": "desktop"}, self.fixture["request"])
        self.assertEqual(form_factor_findings(changed, {"machine_profile": "Standard desktop"}), [])
        self.assertTrue(form_factor_findings({"form_factor": "supplier to propose"}, {"machine_profile": "Laptop"}))

    async def test_real_trace_finishes_with_approved_stage_report_and_one_verified_laptop(self):
        # A model repeating the recorded false fulfillment claim cannot control
        # the terminal report or its recorded completion scope.
        model = _ModelDouble([self.plan()], [OutcomeAssessment(
            decision="complete", reason=self.fixture["recorded_final_answer"]) for _ in range(6)])
        graph = _Harness(self.hub, model, self.temp.name)
        all_events = await self.collect(graph.stream(self.fixture["request"] + "; shortlist only", run_id="stage-report"))
        form = _result(await self.collect(graph.stream_resume("stage-report", True)))
        self.assertEqual(form["approval"]["proposed_value"]["form_factor"], "laptop")
        confirmed = {**form["approval"]["proposed_value"], **self.fixture["confirmed_requirements"]}
        events = await self.collect(graph.stream_resume("stage-report", {
            "approved": True, "context_patch": {"confirmed_requirements": confirmed}}))
        all_events += events
        ranked = _result(events)
        self.assertEqual(ranked["status"], "awaiting_agent_approval")
        award = ranked["outputs"]["advise_award"]["result"]
        self.assertEqual([offer["vendor"] for offer in award["shortlisted_suppliers"]], ["Quasar Computing"])
        self.assertEqual(award["technical_review_count"], 5)
        for vendor in ("Kestrel Digital", "BlueOak Infotech"):
            excluded = next(row for row in award["excluded_quotes"] if row["vendor"] == vendor)
            self.assertTrue(any("form factor" in reason for reason in excluded["technical_review_findings"]))
        graph = _Harness(self.hub, model, self.temp.name)
        events = await self.collect(graph.stream_resume("stage-report", True))
        final = _result(events); all_events += events
        self.assertEqual(final["status"], "completed")
        self.assertEqual(final["workflow_resolution"], "approved_stage_completed")
        self.assertEqual(final["answer"], award["buyer_report"])
        self.assertNotIn("fully completed and fulfilled", final["answer"])
        self.assertNotIn("no further action", final["outcome_assessment"]["reason"])
        self.assertIn("not a contract award", final["answer"])
        self.assertIn("quasar_final_r3.json#QSC-2026-88-R3", final["answer"])
        self.assertNotIn(FinalResponse, [schema for schema, _ in model.calls])
        reviewer = next(e for e in events if e.get("event") == "outcome_review_started")
        self.assertEqual(reviewer["request"]["decision_evidence"]["advise_award"]["decision_summary"], award["decision_summary"])
        workers = [e for e in all_events if e.get("event") == "agent_completed" and e.get("agent_id") == "vendor_quote_file_extractor"]
        self.assertEqual(len(workers), 15)

    async def test_report_cannot_bypass_pending_work_approval_or_stale_generation(self):
        graph = _Harness(self.hub, _ModelDouble([]), self.temp.name)
        award_agent = next(a for a in await self.hub.catalog() if a.agent_id == "award_advisor")
        result = copy.deepcopy(self.fixture["recorded_award"])
        result["decision_summary"] = shortlist_decision_summary(result)
        result["buyer_report"] = shortlist_buyer_report(result["decision_summary"])
        result["buyer_approved"] = True
        result["approval_generation"] = 0
        step = {"step_id": "award", "agent_id": award_agent.agent_id, "agent": graph._agent_record(award_agent), "depends_on": []}
        state = {"approved_plan": [step], "plan_approved": True, "completed_steps": ["award"],
                 "outputs": {"award": {"result": result}}, "approvals": {"award": True}}
        self.assertEqual(graph._terminal_report(state)["answer"], result["buyer_report"])
        for mutation in ({"approvals": {}}, {"plan_approved": False}, {"step_generations": {"award": 1}},
                         {"approval_generations": {"award": 1}}):
            with self.subTest(mutation=mutation):
                self.assertIsNone(graph._terminal_report({**state, **mutation}))
        pending = {"step_id": "rfp", "agent_id": "next_stage", "agent": {}, "depends_on": ["award"]}
        self.assertIsNone(graph._terminal_report({**state, "approved_plan": [step, pending]}))
        # A report-like value from an undeclared result is just evidence.
        undeclared = {**step, "agent": {**step["agent"], "output_schema": {"type": "object"}}}
        self.assertIsNone(graph._terminal_report({**state, "approved_plan": [undeclared]}))
