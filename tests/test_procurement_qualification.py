"""Regressions from the 32 GB/Linux request in trace 80952010."""
from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from procurement_poc.agents import AwardAdvisor
from procurement_poc.dynamic_graph import OutcomeAssessment, WorkflowPlan
from procurement_poc.procurement_qualification import operating_system_matches
from procurement_poc.registry import build_demo_hub
from procurement_poc.tools import DemoTools
from procurement_poc.workflow.evidence import WorkflowEvidence
from support.workflow import _Harness, _ModelDouble, _result, _trace_names


class ProcurementQualificationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="qualification-regression-")
        self.addCleanup(self.temp.cleanup)
        env = patch.dict("os.environ", {"PROCUREMENT_QUOTE_DB": str(Path(self.temp.name) / "quotes.sqlite")})
        env.start(); self.addCleanup(env.stop)
        self.fixture = json.loads((Path(__file__).parent / "fixtures/trace_80952010.json").read_text())

    async def collect(self, stream):
        return [event async for event in stream]

    def test_os_family_matching_preserves_distribution_version_and_uncertainty(self):
        cases = [
            ("Linux", "Ubuntu 24.04 LTS", True), ("Linux", "Debian 12", True),
            ("Linux", "RHEL 9", True), ("GNU/Linux", "Fedora 42", True),
            ("Ubuntu", "Fedora Linux 42", False), ("Ubuntu 24.04 LTS", "Ubuntu 22.04 LTS", False),
            ("Ubuntu 24.04 LTS", "Ubuntu 24.04", False), ("Ubuntu 24.04", "Ubuntu", False),
            ("Ubuntu 24.04", "Ubuntu 24.040", False), ("Ubuntu 24.04", "Ubuntu 24.04.1 LTS", True),
            ("Ubuntu 24.04 LTS", "Ubuntu 24.04.1 LTS", True), ("Ubuntu 24.04.2", "Ubuntu 24.04.1", False),
            ("Ubuntu 24.04 LTS", "Preinstalled Ubuntu 24.04 LTS", True),
            ("RHEL 9", "Red Hat Enterprise Linux 9", True), ("RHEL 9", "Red Hat Enterprise Linux 8", False),
            ("Linux or Windows 11 Pro", "Windows 11 Pro", True), ("Windows 11 Pro", "Windows 11 Home", False),
            ("Linux", "Unix", False), ("Linux", "FreeBSD", False), ("Linux", "superlinuxish", False),
            ("Linux", "No Linux supplied", False), ("Linux", "Windows 11 with Linux support", False),
            ("Linux", "Ubuntu optional", False), ("Linux", "Ubuntu or Windows", False),
            ("Ubuntu", "Windows 11 with Ubuntu WSL", False), ("Linux", "Ubuntu dual-boot Windows", False),
            ("Ubuntu", "Windows/Ubuntu", False), ("Linux", "", False),
        ]
        for required, quoted, expected in cases:
            with self.subTest(required=required, quoted=quoted):
                self.assertEqual(operating_system_matches(required, quoted), expected)

    def evaluate(self):
        tools = DemoTools()
        confirmed = self.fixture["confirmed_requirements"]
        discovery = tools.search_vendor_history(self.fixture["request"], {"confirmed_requirements": confirmed})
        bids = [tools.extract_quote_file(file_id) for file_id in discovery["quote_file_ids"]]
        return tools, bids, discovery["suppliers"], tools.score_bids(bids, confirmed, discovery["suppliers"])

    async def test_recorded_32gb_linux_quotes_qualify_three_and_explain_every_independent_check(self):
        _, bids, _, evaluation = self.evaluate()
        self.assertEqual([bid["vendor"] for bid in evaluation["ranked_bids"]],
                         ["Quasar Computing", "Alpine Systems", "Northstar Compute"])
        checklist = evaluation["qualification_checklist"]
        self.assertEqual(checklist["ram_summary"], {"minimum_gb": 32, "pass": 13, "fail": 1, "review": 1})
        self.assertEqual(len(checklist["rows"]), len(bids))
        rows = {row["vendor"]: row for row in checklist["rows"]}
        self.assertTrue(rows["Quasar Computing"]["qualified"])
        for vendor, field, status in (("Aster Systems", "ram", "pass"), ("Aster Systems", "cpu_requirement", "review"),
                                      ("Aster Systems", "operating_system", "pass"), ("Kestrel Digital", "form_factor", "review"),
                                      ("BlueOak Infotech", "form_factor", "review"), ("Orion Compute", "commercial", "review"),
                                      ("CedarTech Solutions", "ram", "fail"), ("CedarTech Solutions", "cpu_requirement", "review"),
                                      ("Meridian Compute", "ram", "review"), ("Faraday Devices", "delivery", "fail")):
            self.assertEqual(rows[vendor]["checks"][field]["status"], status, (vendor, field))
        self.assertEqual(rows["Aster Systems"]["checks"]["warranty"]["status"], "pass")  # priced extension
        award = await AwardAdvisor().run({"evaluation": evaluation})
        self.assertEqual(award["qualification_checklist"], checklist)
        self.assertIn("13 quotes meet it", award["buyer_report"])
        payload = {"decision_evidence": {"award": {"decision_summary": award["decision_summary"]}}, "raw": "large " * 20000}
        bounded, _, size = WorkflowEvidence._bound_model_payload(payload)
        protected = bounded["decision_evidence"]["award"]["decision_summary"]
        self.assertEqual(protected["ram_summary"], checklist["ram_summary"])
        self.assertEqual(protected["exclusions"], award["excluded_quotes"])
        self.assertEqual(protected["offers"], award["decision_summary"]["offers"])
        self.assertLessEqual(size, 24000)

    async def test_checklist_never_marks_missing_history_or_technical_data_as_pass(self):
        tools, bids, history, _ = self.evaluate()
        history = copy.deepcopy(history)
        target = next(row for row in history if row["name"] == "Quasar Computing")
        target["on_time_delivery_rate"] = None
        evaluation = tools.score_bids(bids, self.fixture["confirmed_requirements"], history)
        row = next(row for row in evaluation["qualification_checklist"]["rows"] if row["vendor"] == target["name"])
        self.assertFalse(row["qualified"])
        self.assertEqual(row["checks"]["history"]["status"], "review")
        self.assertEqual(row["checks"]["operating_system"]["status"], "pass")

    async def test_full_recorded_plan_retains_32gb_checklist_through_approval_and_three_receipts(self):
        model = _ModelDouble([WorkflowPlan.model_validate(self.fixture["full_plan"])],
                             [OutcomeAssessment(decision="complete", reason="All done") for _ in range(8)])
        hub = build_demo_hub(); graph = _Harness(hub, model, self.temp.name)
        events = await self.collect(graph.stream(self.fixture["request"], run_id="recorded-32gb"))
        initial = _result(events)
        self.assertEqual(len(initial["plan"]), 7)
        self.assertNotIn("agent_started", _trace_names(events))
        self.assertNotIn("planner_validation_retry", _trace_names(events))
        form = _result(await self.collect(graph.stream_resume("recorded-32gb", True)))
        confirmed = {**form["approval"]["proposed_value"], **self.fixture["confirmed_requirements"]}
        award = _result(await self.collect(graph.stream_resume("recorded-32gb", {"approved": True, "context_patch": {"confirmed_requirements": confirmed}})))
        self.assertEqual(award["approval"]["result"]["qualified_count"], 3)
        self.assertEqual(award["approval"]["result"]["qualification_checklist"]["ram_summary"]["pass"], 13)
        rfp = _result(await self.collect(graph.stream_resume("recorded-32gb", True)))
        self.assertEqual(rfp["approval"]["agent_id"], "rfp_policy_architect")
        self.assertNotIn("distribute_rfp_to_suppliers", rfp["outputs"])
        graph = _Harness(hub, model, self.temp.name)
        final = _result(await self.collect(graph.stream_resume("recorded-32gb", True)))
        self.assertEqual(final["status"], "completed")
        self.assertEqual(final["replan_count"], 0)
        self.assertEqual(len(final["outputs"]["distribute_rfp_to_suppliers"]["result"]["recipient_results"]), 3)
        self.assertEqual(final["outputs"]["draft_and_approve_rfp"]["result"]["confirmed_requirements"]["minimum_ram_gb"], 32)

    async def test_incomplete_initial_plan_and_failed_repair_never_reach_approval(self):
        incomplete = WorkflowPlan.model_validate(self.fixture["full_plan"])
        incomplete.steps = incomplete.steps[:-2]
        model = _ModelDouble([incomplete, incomplete.model_copy(deep=True)])
        graph = _Harness(build_demo_hub(), model, self.temp.name)
        events = await self.collect(graph.stream(self.fixture["request"], run_id="incomplete"))
        result = _result(events)
        self.assertEqual(result["status"], "awaiting_clarification")
        self.assertEqual(result["approval"]["origin"], "planner_validation")
        self.assertIn("planner_validation_retry", _trace_names(events))
        self.assertNotIn("workflow_planned", _trace_names(events))
        self.assertNotIn("agent_started", _trace_names(events))
        self.assertIn("endpoint coverage", json.dumps(model.calls[1][1]))
        self.assertEqual(result["outputs"], {})

    async def test_unavailable_endpoint_blocks_initial_plan_with_specific_recovery(self):
        hub = build_demo_hub()
        allowed = ",".join(agent.agent_id for agent in await hub.catalog() if agent.planner_enabled and agent.agent_id not in {"supplier_outreach_coordinator", "procurement_rfp_distribution"})
        model = _ModelDouble([WorkflowPlan.model_validate(self.fixture["full_plan"])])
        graph = _Harness(hub, model, self.temp.name)
        with patch.dict("os.environ", {"AGENT_HUB_ALLOWED_AGENT_IDS": allowed}):
            events = await self.collect(graph.stream(self.fixture["request"], run_id="unavailable"))
        result = _result(events)
        self.assertEqual(result["status"], "awaiting_clarification")
        self.assertIn("Supplier Outreach Coordinator", result["clarification_question"])
        self.assertIn("unavailable", result["clarification_question"])
        self.assertNotIn("workflow_planned", _trace_names(events))
        self.assertNotIn("agent_started", _trace_names(events))
