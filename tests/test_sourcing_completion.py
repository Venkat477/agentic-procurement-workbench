"""Default sourcing closes at approved RFP distribution, never at shortlist approval."""
from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from procurement_poc.agents import SupplierOutreachCoordinator
from procurement_poc.dynamic_graph import OutcomeAssessment, PlannedInput, WorkflowPlan
from procurement_poc.procurement_distribution import distribution_outcome, rfp_digest
from procurement_poc.registry import build_demo_hub
from procurement_poc.tools import DemoTools
from support.workflow import _Harness, _ModelDouble, _result, _step


def completion_tail(plan, gate_id, award_id):
    def ref(name, path):
        return PlannedInput(name=name, source="reference", reference=path, literal_value=None)
    result = plan.model_copy(deep=True)
    result.steps = [
        _step("final_rfp", "rfp_policy_architect", depends_on=[gate_id, award_id]),
        _step("distribute_rfp", "supplier_outreach_coordinator", depends_on=["final_rfp"], inputs=[
            ref("rfp", "steps.final_rfp.result"), ref("suppliers", "steps.final_rfp.result.selected_suppliers")]),
    ]
    return result


class SourcingCompletionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="procurement-completion-")
        self.addCleanup(self.temp.cleanup)
        env = patch.dict("os.environ", {"PROCUREMENT_QUOTE_DB": str(Path(self.temp.name) / "quotes.sqlite")})
        env.start(); self.addCleanup(env.stop)
        self.fixture = json.loads((Path(__file__).parent / "fixtures/trace_5b542eef.json").read_text())
        self.hub = build_demo_hub()
        self.calls = []
        invoke = self.hub.invoke_versioned
        async def record(agent, *args):
            self.calls.append(agent)
            return await invoke(agent, *args)
        self.hub.invoke_versioned = record

    async def collect(self, stream):
        return [event async for event in stream]

    def models(self, full=False):
        plan = WorkflowPlan.model_validate(self.fixture["shortlist_plan"])
        tail = completion_tail(plan, "confirm_sop_requirements", "advise_award")
        complete = plan.model_copy(deep=True)
        complete.steps.extend(tail.steps)
        plans = [complete] if full else [plan, complete]
        return _ModelDouble(plans, [OutcomeAssessment(decision="complete", reason="The shortlist is approved; all sourcing is done.") for _ in range(10)])

    async def at_shortlist(self, model, run="sourcing", request=None):
        graph = _Harness(self.hub, model, self.temp.name)
        initial = _result(await self.collect(graph.stream(request or self.fixture["request"], run_id=run)))
        self.assertEqual(initial["status"], "awaiting_plan_approval")
        self.assertTrue(any("final RFP" in criterion for criterion in initial["completion_criteria"]))
        self.assertEqual(self.calls, [])
        form = _result(await self.collect(graph.stream_resume(run, True)))
        confirmed = {**form["approval"]["proposed_value"], **self.fixture["confirmed_requirements"]}
        ranked = _result(await self.collect(graph.stream_resume(run, {"approved": True,
            "context_patch": {"confirmed_requirements": confirmed}})))
        self.assertEqual(ranked["status"], "awaiting_agent_approval")
        return graph, ranked

    async def test_recorded_shortlist_plan_is_repaired_before_approval_and_finishes_after_all_receipts(self):
        model = self.models()
        graph, ranked = await self.at_shortlist(model)
        stored_quotes = ranked["outputs"]["extract_quote_files"]["result"]
        self.assertEqual(len([kind for kind, _ in model.calls if kind is WorkflowPlan]), 2)
        repair = next(messages for kind, messages in model.calls if kind is WorkflowPlan and json.loads(messages[-1][1]).get("plan_validation_feedback"))
        self.assertIn("endpoint coverage", repair[-1][1])
        self.assertNotIn("rfp_policy_architect", self.calls)
        graph = _Harness(self.hub, model, self.temp.name)
        rfp = _result(await self.collect(graph.stream_resume("sourcing", True)))
        self.assertEqual(rfp["run_id"], "sourcing")
        self.assertEqual(rfp["outputs"]["extract_quote_files"]["result"], stored_quotes)
        self.assertEqual(rfp["replan_count"], 0)
        self.assertEqual(rfp["status"], "awaiting_agent_approval")
        self.assertEqual(rfp["approval"]["step_id"], "final_rfp")
        invited = rfp["outputs"]["final_rfp"]["result"]["selected_suppliers"]
        self.assertEqual(invited, ranked["outputs"]["advise_award"]["result"]["shortlist_recipients"])
        self.assertNotIn("supplier_outreach_coordinator", self.calls)
        graph = _Harness(self.hub, model, self.temp.name)
        final = _result(await self.collect(graph.stream_resume("sourcing", True)))
        self.assertEqual(final["status"], "completed")
        dispatch = final["outputs"]["distribute_rfp"]["result"]
        self.assertTrue(dispatch["distribution_complete"])
        self.assertEqual(dispatch["distribution_summary"]["confirmed_recipient_count"], len(invited))
        self.assertEqual({r["vendor_id"] for r in dispatch["recipient_results"]}, {r["vendor_id"] for r in invited})
        self.assertIn("simulated", final["answer"])
        self.assertIn("No email or vendor portal was contacted", final["answer"])
        self.assertNotIn("request the next procurement stage", final["answer"])
        for agent, count in (("vendor_quote_file_extractor", 15), ("vendor_discovery_history_analyst", 1),
                             ("compliance_tco_evaluator", 1), ("award_advisor", 1),
                             ("rfp_policy_architect", 1), ("supplier_outreach_coordinator", 1)):
            self.assertEqual(self.calls.count(agent), count, agent)
        self.assertTrue(all(any("final RFP" in criterion for criterion in state["completion_criteria"])
                            for state in (ranked, rfp, final)))

    async def test_full_initial_plan_requires_final_rfp_approval_and_decline_never_dispatches(self):
        graph, _ = await self.at_shortlist(self.models(full=True))
        rfp = _result(await self.collect(graph.stream_resume("sourcing", True)))
        self.assertEqual(rfp["approval"]["step_id"], "final_rfp")
        self.assertNotIn("supplier_outreach_coordinator", self.calls)
        declined = _result(await self.collect(graph.stream_resume("sourcing", False)))
        self.assertEqual(declined["status"], "cancelled")
        self.assertNotIn("supplier_outreach_coordinator", self.calls)

    async def test_partial_distribution_remains_open_even_after_signal_acknowledgement(self):
        model = self.models(full=True)
        graph, _ = await self.at_shortlist(model)
        await self.collect(graph.stream_resume("sourcing", True))
        original = DemoTools.simulate_rfp_distribution
        def partial(tools, rfp, suppliers):
            result = original(tools, rfp, suppliers)
            result["recipient_results"] = result["recipient_results"][:-1]
            return result
        with patch.object(DemoTools, "simulate_rfp_distribution", partial):
            pending = _result(await self.collect(graph.stream_resume("sourcing", True)))
        self.assertEqual(pending["status"], "awaiting_clarification")
        self.assertFalse(pending["outputs"]["distribute_rfp"]["result"]["distribution_complete"])
        self.assertEqual(self.calls.count("supplier_outreach_coordinator"), 1)
        async with AsyncSqliteSaver.from_conn_string(graph.checkpoint_path) as saver:
            state = dict((await graph._build(saver).aget_state(graph._run_config("sourcing"))).values)
        state["workflow_control_acknowledgements"] = {"distribute_rfp": 0}
        self.assertEqual(graph._workflow_control_requests(state), [])
        with patch("procurement_poc.workflow.outcomes.get_stream_writer", return_value=lambda _: None):
            update = await graph._outcome_review(state)
        self.assertEqual(update["outcome_decision"], "ask_user")
        self.assertIsNone(graph._terminal_report(state))
        self.assertEqual(self.calls.count("supplier_outreach_coordinator"), 1)

    async def test_scope_is_catalog_pinned_and_explicit_shortlist_or_draft_only_is_respected(self):
        graph = _Harness(self.hub, _ModelDouble([]), self.temp.name)
        catalog = await self.hub.catalog()
        for request, expected in ((self.fixture["request"], True),
                                  (self.fixture["request"] + "; shortlist only", False),
                                  ("Only draft an RFP for 500 laptops", False),
                                  ("Prepare and send the final RFP to approved vendors", True),
                                  ("Just prepare and send the final RFP to approved vendors", True),
                                  ("Please source 500 laptops", True),
                                  ("Start a procurement cycle for 500 laptops", True),
                                  ("Analyze procurement spend for last quarter", False),
                                  ("Show purchase order history", False),
                                  ("Show quote source evidence", False),
                                  ("Source 500 laptops; do not send until approval", True),
                                  ("Source 500 laptops; do not send even after approval", False),
                                  ("Source 500 laptops; do not send the RFP", False)):
            self.assertEqual(bool(graph._request_completion_requirements({"request": request}, catalog)), expected, request)
        pinned = graph._request_completion_requirements({"request": self.fixture["request"]}, catalog)
        self.assertEqual(graph._request_completion_requirements({"completion_requirements": pinned, "request": "model suggested shortlist only"}, ()), pinned)

    async def test_unavailable_endpoint_never_becomes_shortlist_completion(self):
        graph = _Harness(self.hub, _ModelDouble([]), self.temp.name)
        requirements = graph._request_completion_requirements({"request": self.fixture["request"]}, await self.hub.catalog())
        state = {"completion_requirements": requirements, "catalog_snapshot": [], "approved_plan": []}
        assessment = graph._enforce_completion_requirements(state, OutcomeAssessment(decision="complete", reason="Shortlist complete"))
        self.assertEqual(assessment.decision, "ask_user")
        self.assertIn("unavailable", assessment.question)

    def receipt_fixture(self):
        recipients = [{"vendor_id": "V1", "name": "One", "email": "one@example.test"},
                      {"vendor_id": "V2", "name": "Two", "email": "two@example.test"}]
        rfp = {"title": "Final RFP", "buyer_approved": True, "document": {"requirements": "500 laptops"}, "selected_suppliers": recipients}
        receipt = {"dispatch_id": "dispatch", "dispatch_status": "simulated_not_sent", "supplier_count": 2,
                   "rfp_digest": rfp_digest(rfp), "recipient_results": [
                       {**row, "status": "simulated_not_sent", "receipt_id": f"receipt-{i}"} for i, row in enumerate(recipients)]}
        return rfp, recipients, receipt

    async def test_receipts_require_exact_coverage_status_identity_and_approved_document(self):
        rfp, recipients, receipt = self.receipt_fixture()
        self.assertTrue(distribution_outcome(rfp, recipients, receipt)["distribution_complete"])
        changes = [lambda r: r["recipient_results"].pop(),
                   lambda r: r["recipient_results"].append(copy.deepcopy(r["recipient_results"][0])),
                   lambda r: r["recipient_results"][0].update(email="other@example.test"),
                   lambda r: r["recipient_results"][0].update(status="failed"),
                   lambda r: r["recipient_results"][0].update(status="pending"),
                   lambda r: r["recipient_results"][0].update(status="unknown"),
                   lambda r: r["recipient_results"][0].pop("receipt_id"),
                   lambda r: r["recipient_results"][0].update(receipt_id="receipt-1"),
                   lambda r: r.update(rfp_digest="old-document"),
                   lambda r: r.update(supplier_count=1),
                   lambda r: r.update(dispatch_status="queued")]
        for index, mutate in enumerate(changes):
            with self.subTest(index=index):
                bad = copy.deepcopy(receipt); mutate(bad)
                result = distribution_outcome(rfp, recipients, bad)
                self.assertFalse(result["distribution_complete"])
                self.assertEqual(result["workflow_control"]["status"], "needs_buyer_input")
                self.assertFalse(result["workflow_control"]["may_be_resolved_by_approval"])

    async def test_changed_address_duplicate_or_unapproved_recipient_is_rejected_before_transport(self):
        rfp, recipients, receipt = self.receipt_fixture()
        class Transport:
            calls = 0
            def distribute_rfp(self, *_):
                self.calls += 1
                return receipt
        transport = Transport(); agent = SupplierOutreachCoordinator(transport)
        for supplied in ([{**recipients[0], "email": "changed@example.test"}, recipients[1]],
                         [*recipients, recipients[0]], [recipients[0]]):
            with self.assertRaises(ValueError):
                await agent.run({"rfp": rfp, "suppliers": supplied})
        with self.assertRaises(ValueError):
            await agent.run({"rfp": {**rfp, "buyer_approved": False}, "suppliers": recipients})
        with self.assertRaises(ValueError):
            await agent.run({"rfp": {**rfp, "document": None}, "suppliers": recipients})
        self.assertEqual(transport.calls, 0)
        tools = DemoTools()
        for supplied in (["One", "Two"], [*recipients, recipients[0]],
                         [{**recipients[0], "email": "changed@example.test"}, recipients[1]]):
            with self.assertRaises(ValueError):
                tools.simulate_rfp_distribution(rfp, supplied)
        with self.assertRaises(ValueError):
            tools.simulate_rfp_distribution({**rfp, "buyer_approved": False}, recipients)
