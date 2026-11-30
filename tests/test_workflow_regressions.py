"""Deterministic workflow lifecycle regressions using isolated temporary state."""

from __future__ import annotations

import asyncio
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from typing import Any
from unittest.mock import patch

from procurement_poc.dynamic_graph import DynamicWorkflowGraph, OutcomeAssessment, PlannedInput, WorkflowPlan
from procurement_poc.agents import AwardAdvisor
from procurement_poc.agent_profiles import AgentProfileStore
from procurement_poc.model_config import ModelConfigStore
from procurement_poc.registry import build_demo_hub
from procurement_poc.quote_repository import SampleVendorQuoteRepository
from procurement_poc.trace_store import WorkflowTraceStore


from support.workflow import _ModelDouble, _HubDouble, _Harness, _step, _plan, _agent, _result, _trace_names


class WorkflowRegressionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="procurement-e2e-")
        self.addCleanup(self.temp.cleanup)

    async def _collect(self, stream: Any) -> list[dict[str, Any]]:
        return [event async for event in stream]

    async def test_initial_plan_strips_old_approval_receipts(self) -> None:
        clarification = WorkflowPlan(
            plan_summary="Need one genuine business detail.",
            goal_statement="Prepare a supported procurement comparison.",
            completion_criteria=[],
            clarification_question="Which delivery location should apply?",
            revisit_step_ids=[],
            steps=[],
        )
        model = _ModelDouble([clarification])
        hub = _HubDouble([_agent(approval_after=True)])
        graph = _Harness(hub, model, self.temp.name)
        old_receipt = {
            "agent_id": "worker",
            "approval_verified": True,
            "result_ref": "memory.latest.approved_agent_results.0.result",
            "result": {"buyer_approved": True, "suppliers": ["old supplier"]},
        }
        memory = {
            "latest": {"requirement": "source 500 developer laptops", "approved_agent_results": [old_receipt]},
            "previous": [],
            "approved_agent_results": [old_receipt],
        }

        events = await self._collect(graph.stream("source 500 developer laptops", conversation_memory=memory, run_id="fresh-run"))

        result = _result(events)
        planner_prompt = json.loads(model.calls[0][1][-1][1])
        self.assertEqual(planner_prompt["planning_phase"], "initial_plan")
        self.assertEqual(planner_prompt["conversation_memory"]["approved_agent_results"], [])
        self.assertEqual(planner_prompt["conversation_memory"]["latest"]["approved_agent_results"], [])
        self.assertEqual(result["status"], "awaiting_clarification")
        self.assertEqual(hub.invocations, [])

    async def test_request_context_contracts_bind_canonically(self) -> None:
        bindings = DynamicWorkflowGraph._planned_inputs_to_dict(
            [],
            "consumer",
            input_schema={
                "type": "object",
                "properties": {"request": {"type": "string"}, "context": {"type": "object"}},
                "required": ["request", "context"],
            },
        )

        self.assertEqual(bindings, {"request": {"$ref": "request"}, "context": {"$ref": "context"}})

    async def test_optional_null_literal_is_omitted_and_required_null_is_rejected(self) -> None:
        schema = {
            "type": "object",
            "properties": {
                "request": {"type": "string"},
                "context": {"type": "object"},
                "shortlist_size": {"type": "integer"},
            },
            "required": ["request", "context"],
        }
        bindings = DynamicWorkflowGraph._planned_inputs_to_dict(
            [
                PlannedInput(name="request", source="literal", reference=None, literal_value="as typed"),
                PlannedInput(name="context", source="literal", reference=None, literal_value=None),
                PlannedInput(name="shortlist_size", source="literal", reference=None, literal_value=None),
            ],
            "evaluation",
            input_schema=schema,
        )
        self.assertEqual(bindings, {"request": {"$ref": "request"}, "context": {"$ref": "context"}})

        with self.assertRaisesRegex(ValueError, "literal bindings require only a non-null scalar value"):
            DynamicWorkflowGraph._planned_inputs_to_dict(
                [PlannedInput(name="required_count", source="literal", reference=None, literal_value=None)],
                "evaluation",
                input_schema={
                    "type": "object",
                    "properties": {"required_count": {"type": "integer"}},
                    "required": ["required_count"],
                },
            )

    async def test_llm_optional_null_input_is_normalized_in_the_real_graph(self) -> None:
        request = "source laptops"
        context = {"region": "west"}
        spec = _agent(input_schema={
            "type": "object",
            "properties": {
                "request": {"type": "string"},
                "context": {"type": "object"},
                "shortlist_size": {"type": "integer"},
            },
            "required": ["request", "context"],
            "additionalProperties": False,
        })
        step = _step("work", inputs=[
            PlannedInput(name="request", source="literal", reference=None, literal_value=request),
            PlannedInput(name="context", source="literal", reference=None, literal_value=None),
            PlannedInput(name="shortlist_size", source="literal", reference=None, literal_value=None),
        ])
        model = _ModelDouble(
            [_plan(step)],
            [OutcomeAssessment(decision="complete", reason="The registered agent completed the request.")],
        )
        hub = _HubDouble([spec])
        graph = _Harness(hub, model, self.temp.name)

        drafted = await self._collect(graph.stream(request, context, "null-input-run"))
        result = _result(drafted)
        self.assertEqual(result["status"], "awaiting_plan_approval")
        self.assertEqual(result["plan"][0]["inputs"], {
            "request": {"$ref": "request"},
            "context": {"$ref": "context"},
        })
        self.assertEqual(hub.invocations, [])

        executed = await self._collect(graph.stream_resume("null-input-run", True))
        self.assertEqual(_result(executed)["status"], "completed")
        self.assertEqual(hub.invocations, [("worker", {"request": request, "context": context})])

    async def test_plan_approval_precedes_execution_and_same_run_resumes(self) -> None:
        plan = _plan(_step("work"))
        model = _ModelDouble(
            [plan],
            [OutcomeAssessment(decision="complete", reason="The registered result meets the requested criterion.")],
        )
        hub = _HubDouble([_agent()])
        graph = _Harness(hub, model, self.temp.name)

        drafted = await self._collect(graph.stream("complete the request", run_id="approval-run"))
        draft_result = _result(drafted)
        self.assertEqual(draft_result["status"], "awaiting_plan_approval")
        self.assertEqual(draft_result["run_id"], "approval-run")
        self.assertEqual(hub.invocations, [])
        self.assertNotIn("agent_started", _trace_names(drafted))

        resumed = await self._collect(graph.stream_resume("approval-run", {"approved": True}))
        final_result = _result(resumed)
        self.assertEqual(final_result["status"], "completed")
        self.assertEqual(final_result["run_id"], "approval-run")
        self.assertEqual(len(hub.invocations), 1)
        self.assertIn("agent_started", _trace_names(resumed))
        self.assertEqual(final_result["answer"], "The deterministic workflow completed from registered evidence.")

    async def test_blocked_approved_input_cannot_be_invoked_or_marked_complete(self) -> None:
        source = _agent(
            agent_id="award_advisor",
            output_schema={
                "type": "object",
                "properties": {
                    "requires_buyer_approval": {"type": "boolean"},
                    "no_qualification_explanation": {"type": "string"},
                    "selected_suppliers": {"type": "array"},
                },
                "required": ["requires_buyer_approval", "no_qualification_explanation", "selected_suppliers"],
                "additionalProperties": False,
            },
            approval_after=True,
            approval_after_condition={"field": "requires_buyer_approval", "equals": True},
        )
        downstream = _agent(
            agent_id="rfp_policy_architect",
            input_schema={
                "type": "object",
                "properties": {
                    "award": {
                        "type": "object",
                        "x-approved-agent-ref": "award_advisor",
                        "x-approved-result-path": "",
                    },
                },
                "required": ["award"],
                "additionalProperties": False,
            },
        )
        plan = _plan(
            _step("award", "award_advisor"),
            _step(
                "rfp",
                "rfp_policy_architect",
                depends_on=["award"],
                inputs=[PlannedInput(
                    name="award",
                    source="reference",
                    reference="steps.award.result",
                    literal_value=None,
                )],
            ),
        )
        model = _ModelDouble(
            [plan],
            [
                OutcomeAssessment(decision="complete", reason="The workflow appears complete."),
                OutcomeAssessment(decision="complete", reason="The workflow appears complete."),
            ],
        )
        hub = _HubDouble(
            [source, downstream],
            responses={
                "award_advisor": {
                    "requires_buyer_approval": False,
                    "no_qualification_explanation": "No suppliers met the confirmed 30-day delivery limit.",
                    "selected_suppliers": [],
                },
            },
        )
        graph = _Harness(hub, model, self.temp.name)

        drafted = await self._collect(graph.stream("shortlist suppliers and prepare an RFP", run_id="blocked-approval-run"))
        self.assertEqual(_result(drafted)["status"], "awaiting_plan_approval")
        resumed = await self._collect(graph.stream_resume("blocked-approval-run", True))

        result = _result(resumed)
        self.assertEqual(result["status"], "awaiting_clarification")
        self.assertEqual(result["outcome_decision"], "ask_user")
        self.assertIn("No suppliers met the confirmed 30-day delivery limit", result["approval"]["question"])
        self.assertEqual([agent_id for agent_id, _ in hub.invocations], ["award_advisor"])
        self.assertIn("agent_step_blocked", _trace_names(resumed))
        self.assertIn("outcome_pending_plan_enforced", _trace_names(resumed))
        self.assertIn("outcome_completion_blocked", _trace_names(resumed))
        self.assertNotIn("agent_started", [
            event.get("event") for event in resumed
            if event.get("kind") == "trace_event" and event.get("step_id") == "rfp"
        ])

    async def test_agent_declared_unresolved_evidence_requires_buyer_direction(self) -> None:
        workflow_control_schema = {
            "type": "object",
            "properties": {
                "status": {"type": "string", "enum": ["needs_buyer_input"]},
                "reason": {"type": "string"},
                "question": {"type": "string"},
                "resolvable_by_agent_ids": {"type": "array", "items": {"type": "string"}},
                "resolves_step_ids": {"type": "array", "items": {"type": "string"}},
                "may_be_resolved_by_approval": {"type": "boolean"},
            },
            "required": ["status", "reason", "question", "resolvable_by_agent_ids", "resolves_step_ids", "may_be_resolved_by_approval"],
            "additionalProperties": False,
        }
        spec = _agent(output_schema={
            "type": "object",
            "properties": {"value": {"type": "string"}, "workflow_control": workflow_control_schema},
            "required": ["value", "workflow_control"],
            "additionalProperties": False,
        })
        model = _ModelDouble(
            [_plan(_step("evaluate"))],
            [OutcomeAssessment(decision="complete", reason="The evaluation report was generated.")],
        )
        hub = _HubDouble(
            [spec],
            responses={"worker": {
                "value": "No award-ready supplier yet.",
                "workflow_control": {
                    "status": "needs_buyer_input",
                    "reason": "Three quotes need technical review and two are missing commercial data.",
                    "question": "Would you like to provide updated evidence or proceed with the current results?",
                    "resolvable_by_agent_ids": [],
                    "resolves_step_ids": [],
                    "may_be_resolved_by_approval": False,
                },
            }},
        )
        graph = _Harness(hub, model, self.temp.name)

        drafted = await self._collect(graph.stream("evaluate the supplier quotes", run_id="agent-control-run"))
        self.assertEqual(_result(drafted)["status"], "awaiting_plan_approval")
        resumed = await self._collect(graph.stream_resume("agent-control-run", True))
        result = _result(resumed)

        self.assertEqual(result["status"], "awaiting_clarification")
        self.assertEqual(result["outcome_decision"], "ask_user")
        self.assertIn("updated evidence", result["approval"]["question"])
        self.assertIn("workflow_control_requires_buyer", _trace_names(resumed))

    async def test_award_advisor_declares_unresolved_supplier_evidence(self) -> None:
        result = await AwardAdvisor().run({"evaluation": {
            "ranked_bids": [],
            "shortlist": [],
            "technical_review_bids": [{"vendor": "Meridian Compute"}],
            "incomplete_bids": [{"vendor": "CedarTech Solutions"}],
            "unscored_bids": [{"vendor": "Quasar Computing"}],
            "ineligible_bids": [],
            "historical_supplier_ranking": [],
            "award_ready_count": 0,
            "hard_constraint_eligible_count": 1,
            "quote_count_evaluated": 3,
            "evaluation_status": "technical_review_required",
            "no_match_reasons": {},
        }})

        control = result["workflow_control"]
        self.assertEqual(control["status"], "needs_buyer_input")
        self.assertIn("technical review", control["reason"])
        self.assertIn("commercial data", control["reason"])
        self.assertIn("verified history", control["reason"])
        self.assertFalse(control["may_be_resolved_by_approval"])
        with patch.dict("os.environ", {"PROCUREMENT_QUOTE_DB": str(Path(self.temp.name) / "demo-quotes.sqlite")}):
            specs = await build_demo_hub().catalog()
        award_spec = next(agent for agent in specs if agent.agent_id == "award_advisor")
        DynamicWorkflowGraph._validate_json_schema_value(result, award_spec.output_schema, "award_advisor.result")

    async def test_all_hard_failures_offer_revision_instead_of_empty_shortlist_approval(self) -> None:
        result = await AwardAdvisor().run({"evaluation": {
            "ranked_bids": [], "shortlist": [], "award_ready_count": 0,
            "quote_count_evaluated": 2, "evaluation_status": "no_eligible_candidates",
            "ineligible_bids": [{"vendor": "A"}, {"vendor": "B"}],
            "no_match_reasons": {"Capacity below confirmed minimum": 2},
        }})
        self.assertFalse(result["requires_buyer_approval"])
        control = result["workflow_control"]
        self.assertEqual(control["status"], "needs_buyer_input")
        self.assertIn("Capacity below confirmed minimum", control["reason"])
        self.assertIn("update your requirements", control["question"])
        self.assertNotIn("proceed using", control["question"])

    async def test_no_match_revision_reopens_saved_form_and_replans_dependents(self) -> None:
        # Exercise both the direct UI action and the trace's conversational path.
        for mode in ("button", "conversation", "stop", "unchanged"):
            with self.subTest(mode=mode):
                await self._exercise_input_revision(mode)

    async def test_input_revision_does_not_reuse_downstream_confirmation(self) -> None:
        def gate_step(step_id: str, dependencies: list[str]) -> dict[str, Any]:
            return {"step_id": step_id, "agent_id": step_id, "depends_on": dependencies,
                    "agent": {"agent_id": step_id, "input_gate": step_id,
                              "input_gate_schema": {"confirmation_required": True, "policy_version": "p1"}}}
        state = {
            "run_id": "dependent-confirmation", "plan": [gate_step("source", []), gate_step("dependent", ["source"])],
            "context": {"source": {"capacity": 32}, "dependent": {"old_approval": True}},
            "outputs": {key: {"agent_id": key, "result": {"policy_version": "p1"}}
                        for key in ("source", "dependent")},
            "approvals": {"source": True, "dependent": True},
            "completed_generations": {"source": 0, "dependent": 0},
            "approval_generations": {"source": 0, "dependent": 0},
            "step_generations": {"source": 0, "dependent": 0},
            "replan_step_ids": ["dependent"], "input_revision_review_required": True,
        }
        graph = _Harness(_HubDouble([]), _ModelDouble([]), self.temp.name)
        update = graph._prepare_replan(state)
        revised_state = {**state, **update, "approvals": {**state["approvals"], **update["approvals"]},
                         "step_generations": {**state["step_generations"], **update["step_generations"]}}
        self.assertEqual(graph._completed_step_ids(revised_state), {"source"})
        self.assertEqual(set(graph._confirmed_gate_records(revised_state)), {"source"})

    async def _exercise_input_revision(self, mode: str) -> None:
        directory = Path(self.temp.name) / mode
        directory.mkdir()
        schema = {"type": "object", "properties": {"capacity": {"type": "integer"}},
                  "required": ["capacity"], "additionalProperties": False}
        gate = replace(_agent(agent_id="requirements", output_schema={"type": "object"}),
                       input_gate="purchase_parameters", input_gate_schema={
                           "confirmation_required": True, "policy_version": "policy-v1",
                           "schema_from_result": "confirmation_schema",
                           "proposed_value_from_result": "proposed_requirements",
                       })
        evaluator = _agent(agent_id="evaluator", input_schema={
            "type": "object", "properties": {
                "parameters": {"type": "object", "x-input-gate-ref": "purchase_parameters"}},
            "required": ["parameters"],
        }, output_schema={"type": "object", "properties": {"workflow_control": {"type": ["object", "null"]}}})
        evaluation_step = _step("evaluate", "evaluator", depends_on=["requirements"], inputs=[
            PlannedInput(name="parameters", source="reference", reference="context.purchase_parameters", literal_value=None),
        ])
        report = _step("report", "reporter", depends_on=["evaluate"])
        initial = _plan(_step("requirements", "requirements"), _step("unrelated", "worker"), evaluation_step, report)
        revised_plan = _plan(evaluation_step, report)
        model = _ModelDouble(
            [initial, revised_plan],
            [OutcomeAssessment(decision="continue", reason="Evaluate the confirmed parameters."),
             OutcomeAssessment(decision="complete", reason="The no-match report exists."),
             OutcomeAssessment(decision="complete", reason="The revised evaluation is available."),
             OutcomeAssessment(decision="complete", reason="The final report meets the goal.")],
        )
        hub = _HubDouble([gate, evaluator, _agent(), _agent(agent_id="reporter")], responses={
            "requirements": {"policy_version": "policy-v1", "confirmation_schema": schema,
                             "proposed_requirements": {"capacity": 32},
                             "evidence": [{"field": "capacity", "source": "POLICY-1", "schema_constraint": {"minimum": 32}}]},
            "evaluator": {"workflow_control": {
                "status": "needs_buyer_input", "reason": "No records meet capacity 64.",
                "question": "Update the requirements or provide new evidence?",
                "resolvable_by_agent_ids": [], "resolves_step_ids": [], "may_be_resolved_by_approval": False,
            }},
        })
        graph = _Harness(hub, model, str(directory))
        rid = "revision-" + mode
        drafted = _result(await self._collect(graph.stream("Source equipment", run_id=rid, conversation_memory={
            "latest": None, "previous": [], "approved_agent_results": [{
                "approval_verified": True, "agent_id": "reporter", "result": {"buyer_approved": True},
            }],
        })))
        self.assertEqual(drafted["status"], "awaiting_plan_approval")
        form = _result(await self._collect(graph.stream_resume(rid, True)))
        self.assertEqual(form["approval"]["input_key"], "purchase_parameters")
        paused = _result(await self._collect(graph.stream_resume(rid, {
            "approved": True, "context_patch": {"purchase_parameters": {"capacity": 64}},
        })))
        self.assertEqual(paused["status"], "awaiting_clarification")
        self.assertFalse(paused["approval"]["retry_saved_approvals"])
        self.assertEqual(paused["approval"]["input_revision_options"][0]["step_id"], "requirements")
        calls_before = len(hub.invocations)
        decision = {"approved": True, "revise_input_step_id": "requirements"} if mode != "conversation" else {
            "approved": True, "clarification_response": "let me update the requirements",
        }
        revision_events = await self._collect(graph.stream_resume(rid, decision))
        form = _result(revision_events)
        self.assertEqual(form["status"], "awaiting_external_input")
        self.assertTrue(form["approval"]["revision"])
        self.assertEqual(form["approval"]["proposed_value"], {"capacity": 64})
        self.assertEqual(form["approval"]["input_schema"]["properties"]["capacity"]["minimum"], 32)
        self.assertEqual(len(hub.invocations), calls_before)
        self.assertNotIn("planner_validation_failed", _trace_names(revision_events))

        if mode in {"stop", "unchanged"}:
            if mode == "unchanged":
                unchanged = _result(await self._collect(graph.stream_resume(rid, {
                    "approved": True, "context_patch": {"purchase_parameters": {"capacity": 64}},
                })))
                self.assertEqual(unchanged["status"], "awaiting_clarification")
                self.assertIn("unchanged", unchanged["approval"]["question"])
            stopped = _result(await self._collect(graph.stream_resume(rid, False)))
            self.assertEqual(stopped["status"], "cancelled")
            self.assertEqual(stopped["workflow_resolution"], "user_stopped_unfulfilled")
            self.assertEqual(len(hub.invocations), calls_before)
            return

        # Restore a fresh graph object from the checkpoint before submitting edits.
        graph = _Harness(hub, model, str(directory))
        invalid = _result(await self._collect(graph.stream_resume(rid, {
            "approved": True, "context_patch": {"purchase_parameters": {"capacity": 16}},
        })))
        self.assertEqual(invalid["status"], "awaiting_external_input")
        self.assertIn("32", invalid["approval"]["validation_error"])
        self.assertEqual(invalid["approval"]["proposed_value"], {"capacity": 64})
        revised = _result(await self._collect(graph.stream_resume(rid, {
            "approved": True, "context_patch": {"purchase_parameters": {"capacity": 32}},
        })))
        self.assertEqual(revised["status"], "awaiting_plan_approval")
        self.assertTrue(revised["approval"]["replan"])
        self.assertNotIn("evaluate", revised["outputs"])
        self.assertIn("unrelated", revised["outputs"])
        self.assertEqual(len(hub.invocations), calls_before)
        prompt = [json.loads(messages[-1][1]) for kind, messages in model.calls if kind is WorkflowPlan][-1]
        self.assertEqual(prompt["buyer_confirmed_context"]["purchase_parameters"]["value"], {"capacity": 32})
        self.assertEqual(prompt["conversation_memory"]["approved_agent_results"], [])
        hub.responses["evaluator"] = {"workflow_control": None}
        final = _result(await self._collect(graph.stream_resume(rid, True)))
        self.assertEqual(final["status"], "completed")
        self.assertEqual([inputs["parameters"]["capacity"] for aid, inputs in hub.invocations if aid == "evaluator"], [64, 32])
        self.assertEqual(sum(aid == "requirements" for aid, _ in hub.invocations), 1)
        self.assertEqual(sum(aid == "worker" for aid, _ in hub.invocations), 1)
        self.assertEqual(sum(aid == "reporter" for aid, _ in hub.invocations), 1)

    async def test_pending_declared_resolver_must_mark_control_resolved(self) -> None:
        control_schema = {
            "type": "object",
            "properties": {
                "status": {"type": "string", "enum": ["needs_buyer_input", "resolved"]},
                "reason": {"type": "string"},
                "question": {"type": "string"},
                "resolvable_by_agent_ids": {"type": "array", "items": {"type": "string"}},
                "resolves_step_ids": {"type": "array", "items": {"type": "string"}},
                "may_be_resolved_by_approval": {"type": "boolean"},
            },
            "required": ["status", "reason", "question", "resolvable_by_agent_ids", "resolves_step_ids", "may_be_resolved_by_approval"],
            "additionalProperties": False,
        }
        source = _agent(agent_id="evaluator", output_schema={
            "type": "object",
            "properties": {"value": {"type": "string"}, "workflow_control": control_schema},
            "required": ["value", "workflow_control"],
            "additionalProperties": False,
        })
        resolver = _agent(agent_id="technical_review_agent", output_schema={
            "type": "object",
            "properties": {"workflow_control": control_schema},
            "required": ["workflow_control"],
            "additionalProperties": False,
        })
        plan = _plan(
            _step("evaluate", "evaluator"),
            _step("technical_review", "technical_review_agent", depends_on=["evaluate"]),
        )
        model = _ModelDouble(
            [plan],
            [
                OutcomeAssessment(decision="complete", reason="The evaluator returned a report."),
                OutcomeAssessment(decision="complete", reason="The review resolved the evidence gap."),
            ],
        )
        hub = _HubDouble([source, resolver], responses={
            "evaluator": {
                "value": "Review is needed.",
                "workflow_control": {
                    "status": "needs_buyer_input",
                    "reason": "Technical evidence needs review.",
                    "question": "Provide or review the technical evidence?",
                    "resolvable_by_agent_ids": ["technical_review_agent"],
                    "resolves_step_ids": [],
                    "may_be_resolved_by_approval": False,
                },
            },
            "technical_review_agent": {
                "workflow_control": {
                    "status": "resolved",
                    "reason": "The technical evidence was reviewed.",
                    "question": "",
                    "resolvable_by_agent_ids": [],
                    "resolves_step_ids": ["evaluate"],
                    "may_be_resolved_by_approval": False,
                },
            },
        })
        graph = _Harness(hub, model, self.temp.name)

        drafted = await self._collect(graph.stream("evaluate and review supplier evidence", run_id="resolver-signal-run"))
        self.assertEqual(_result(drafted)["status"], "awaiting_plan_approval")
        resumed = await self._collect(graph.stream_resume("resolver-signal-run", True))
        result = _result(resumed)

        self.assertEqual(result["status"], "completed")
        self.assertEqual([agent_id for agent_id, _ in hub.invocations], ["evaluator", "technical_review_agent"])
        self.assertIn("workflow_control_delegated", _trace_names(resumed))

    async def test_invalid_plan_retry_is_fresh_and_preserves_saved_buyer_inputs(self) -> None:
        invalid_plan = _plan(_step("bad", "not_registered"))
        corrected_plan = _plan(_step("work"))
        model = _ModelDouble(
            [invalid_plan, invalid_plan, corrected_plan],
            [OutcomeAssessment(decision="complete", reason="The saved buyer inputs reached the registered agent.")],
        )
        hub = _HubDouble([_agent(input_schema={
            "type": "object",
            "properties": {"context": {"type": "object"}},
            "required": ["context"],
            "additionalProperties": False,
        })])
        graph = _Harness(hub, model, self.temp.name)
        context = {"confirmed_requirements": {"machine_profile": "standard developer"}}
        old_receipt = {
            "agent_id": "worker",
            "approval_verified": True,
            "result_ref": "memory.latest.approved_agent_results.0.result",
            "result": {"buyer_approved": True, "suppliers": ["old supplier"]},
        }
        memory = {
            "latest": {"requirement": "older sourcing request", "approved_agent_results": [old_receipt]},
            "previous": [],
            "approved_agent_results": [old_receipt],
        }

        failed = await self._collect(
            graph.stream("buy standard developer laptops", context, "retry-run", memory)
        )
        failed_result = _result(failed)
        self.assertEqual(failed_result["status"], "awaiting_clarification")
        self.assertEqual(failed_result["approval"]["origin"], "planner_validation")
        self.assertEqual(hub.invocations, [])

        retried = await self._collect(graph.stream_resume("retry-run", {"retry_planner": True}))
        retry_result = _result(retried)
        self.assertEqual(retry_result["status"], "awaiting_plan_approval")
        self.assertEqual(retry_result["run_id"], "retry-run")
        retry_prompts = [
            json.loads(messages[-1][1])
            for schema, messages in model.calls
            if schema is WorkflowPlan
        ]
        self.assertEqual([prompt["planning_phase"] for prompt in retry_prompts], ["initial_plan"] * 3)
        self.assertEqual(retry_prompts[-1]["requirement"], "buy standard developer laptops")
        self.assertEqual(
            retry_prompts[-1]["available_context"]["fields"]["confirmed_requirements"]["fields"]["machine_profile"],
            {"type": "string"},
        )
        self.assertEqual(retry_prompts[-1]["conversation_memory"]["approved_agent_results"], [])
        self.assertIn("planner_retry_reclassified", _trace_names(retried))
        self.assertEqual(hub.invocations, [])

        executed = await self._collect(graph.stream_resume("retry-run", {"approved": True}))
        self.assertEqual(_result(executed)["status"], "completed")
        self.assertEqual(hub.invocations, [("worker", {"context": context})])

    async def test_invalid_plan_is_repaired_and_revalidated_before_approval(self) -> None:
        invalid_plan = _plan(_step("bad", "not_registered"))
        corrected_plan = _plan(_step("work"))
        model = _ModelDouble([invalid_plan, corrected_plan])
        hub = _HubDouble([_agent()])
        graph = _Harness(hub, model, self.temp.name)

        events = await self._collect(graph.stream("complete the request", run_id="repair-run"))
        result = _result(events)

        self.assertEqual(result["status"], "awaiting_plan_approval")
        self.assertEqual([step["step_id"] for step in result["plan"]], ["work"])
        self.assertIn("planner_validation_retry", _trace_names(events))
        self.assertIn("planner_repair_completed", _trace_names(events))
        self.assertEqual(hub.invocations, [])

    async def test_outcome_replan_is_approved_before_new_work_runs(self) -> None:
        model = _ModelDouble(
            [_plan(_step("first")), _plan(_step("second"))],
            [
                OutcomeAssessment(decision="replan", reason="A registered step is still needed to complete the goal."),
                OutcomeAssessment(decision="complete", reason="Both registered results now support completion."),
            ],
        )
        hub = _HubDouble([_agent()])
        graph = _Harness(hub, model, self.temp.name)

        initial = await self._collect(graph.stream("finish all required work", run_id="replan-run"))
        self.assertEqual(_result(initial)["status"], "awaiting_plan_approval")
        self.assertEqual(hub.invocations, [])

        after_initial_approval = await self._collect(graph.stream_resume("replan-run", True))
        revised = _result(after_initial_approval)
        self.assertEqual(revised["status"], "awaiting_plan_approval")
        self.assertEqual(revised["run_id"], "replan-run")
        self.assertEqual([call[1] for call in hub.invocations], [{},])
        self.assertEqual([step["step_id"] for step in revised["plan"]], ["first", "second"])
        replanned_events = [
            event for event in after_initial_approval
            if event.get("kind") == "trace_event" and event.get("event") == "workflow_replanned"
        ]
        self.assertTrue(replanned_events)
        self.assertTrue(replanned_events[-1].get("graph_changed"))

        after_replan_approval = await self._collect(graph.stream_resume("replan-run", True))
        completed = _result(after_replan_approval)
        self.assertEqual(completed["status"], "completed")
        self.assertEqual(len(hub.invocations), 2)

    async def test_parallel_fanout_joins_all_items_before_outcome_review(self) -> None:
        spec = _agent(
            input_schema={
                "type": "object",
                "properties": {"item": {"type": "string"}},
                "required": ["item"],
                "additionalProperties": False,
            },
        )
        fanout = _step(
            "extract",
            for_each="$ref:context.items",
            inputs=[PlannedInput(name="item", source="fan_out_item", reference=None, literal_value=None)],
        )
        model = _ModelDouble(
            [_plan(fanout)],
            [OutcomeAssessment(decision="complete", reason="All source items were extracted.")],
        )
        hub = _HubDouble([spec], barrier_count=3, slow_item="slow")
        graph = _Harness(hub, model, self.temp.name)

        drafted = await self._collect(graph.stream("extract every supplied item", {"items": ["slow", "fast-a", "fast-b"]}, "fanout-run"))
        self.assertEqual(_result(drafted)["status"], "awaiting_plan_approval")
        self.assertEqual(hub.invocations, [])

        execution_task = asyncio.create_task(self._collect(graph.stream_resume("fanout-run", True)))
        await asyncio.wait_for(hub.all_started.wait(), timeout=5)
        self.assertGreater(hub.max_active, 1)
        hub.release_slow.set()
        executed = await execution_task
        completed = _result(executed)
        self.assertEqual(completed["status"], "completed")
        self.assertEqual(len(hub.invocations), 3)
        self.assertGreater(hub.max_active, 1)
        trace_names = _trace_names(executed)
        self.assertEqual(trace_names.count("agent_completed"), 3)
        self.assertLess(trace_names.index("fanout_joined"), trace_names.index("outcome_review_started"))
        self.assertEqual([call[1]["item"] for call in hub.invocations], ["slow", "fast-a", "fast-b"])

    async def test_trace_store_closes_connections_and_keeps_concurrent_events(self) -> None:
        store = WorkflowTraceStore(Path(self.temp.name) / "trace.sqlite")

        def write_event(index: int) -> None:
            store.record_event({
                "kind": "trace_event",
                "event": "workflow_started",
                "run_id": f"trace-{index}",
                "timestamp": f"2026-01-01T00:00:{index:02d}+00:00",
                "request": {"requirement": f"request {index}"},
            }, "conversation")

        await asyncio.gather(*(asyncio.to_thread(write_event, index) for index in range(12)))

        runs = store.list_runs("conversation")
        self.assertEqual(len(runs), 12)
        self.assertEqual(len(store.list_conversations()), 1)

    async def test_other_local_sqlite_stores_commit_and_close(self) -> None:
        model_store = ModelConfigStore(Path(self.temp.name) / "models.sqlite")
        self.assertTrue(model_store.load().model)

        profiles = AgentProfileStore(Path(self.temp.name) / "profiles.sqlite")
        profiles.save("worker", "Test role", "Use only the declared inputs.")
        self.assertEqual(profiles.get("worker")["description"], "Test role")

        quotes = SampleVendorQuoteRepository(database_path=Path(self.temp.name) / "quotes.sqlite")
        quote_files = quotes.search(None, None)
        self.assertTrue(quote_files)
        normalized = quotes.extract_and_store(quote_files[0]["quote_file_id"])
        self.assertTrue(normalized["record_id"])


if __name__ == "__main__":
    unittest.main()
