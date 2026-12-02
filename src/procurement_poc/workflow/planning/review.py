"""Validate and repair one planner draft, or return a recoverable buyer decision."""
from __future__ import annotations

import json
import uuid
from time import perf_counter
from typing import Any

from procurement_poc.workflow.contracts import PlannedStep, WorkflowPlan, MissingPlanInputError, GraphState
from procurement_poc.workflow.planning.contracts import PlannerDraft, PlanningContext, PlanDecision


from .ports import ReviewPorts


class PlanningReview:
    def __init__(self, ports: ReviewPorts) -> None:
        self.ports = ports

    async def _review_planner_draft(self, state: GraphState, context: PlanningContext, draft: PlannerDraft, planner, writer) -> PlanDecision | dict[str, Any]:
        is_replan = context.is_replan
        discovered_by_id = context.discovered_by_id
        agent_specs = context.agent_specs
        catalog = context.catalog
        completion_requirements = context.completion_requirements
        permitted_tool_ids = context.permitted_tool_ids
        completed_ids = context.completed_ids
        previous_plan = context.previous_plan
        completed_records = context.completed_records
        planner_conversation_memory = context.planner_conversation_memory
        payload = context.payload
        plan = draft.plan
        structured = draft.structured
        schema_validation_error = draft.schema_validation_error
        model_config = state.get("llm_config", {})
        model_name = model_config.get("model", "configured model")
        provider = model_config.get("provider", "unknown")
        system_prompt = self.ports.planner_instructions()
        buyer_is_updating_scope = is_replan and (
            state.get("replan_reason") == "buyer clarification received"
            or state.get("input_revision_review_required")
        )
        goal_statement = (
            plan.goal_statement.strip()
            if not is_replan or buyer_is_updating_scope
            else str(state.get("goal_statement") or plan.goal_statement).strip()
        )
        completion_criteria = (
            list(plan.completion_criteria)
            if not is_replan or buyer_is_updating_scope
            else list(state.get("completion_criteria") or plan.completion_criteria)
        )
        clarification_question = plan.clarification_question
        if not clarification_question and (not goal_statement or not completion_criteria):
            clarification_question = "What outcome should count as complete for this request?"
        usage_records = draft.usage_records

        def clarification_update(question: str, origin: str = "planner") -> dict[str, Any]:
            writer(self.ports.trace_event("clarification_needed", state["run_id"], question=question, origin=origin, message=question))
            recovery_plan = previous_plan if is_replan and previous_plan else completed_records
            recovery_approved_plan = state.get("approved_plan")
            if not isinstance(recovery_approved_plan, list) or (is_replan and not recovery_approved_plan and previous_plan):
                recovery_approved_plan = recovery_plan if is_replan else []
            return {
                "plan": recovery_plan,
                "approved_plan": recovery_approved_plan,
                "plan_summary": state.get("plan_summary") if is_replan and previous_plan else plan.plan_summary,
                "goal_statement": goal_statement,
                "completion_criteria": completion_criteria,
                "completion_requirements": completion_requirements,
                "clarification_question": question,
                "clarification_origin": origin,
                "clarification_replan_pending": False,
                "catalog_snapshot": catalog,
                "workspace_allowed_agent_ids": [agent.agent_id for agent in agent_specs],
                "workspace_allowed_tool_ids": permitted_tool_ids,
                "status": "needs_clarification",
                "events": [{"step": "planner", "status": "clarification_needed"}],
                "llm_usage": usage_records,
            }

        def normalize_clarification_question(question: str | None, candidate_steps: list[PlannedStep]) -> str | None:
            """Suppress questions already answered by a confirmation gate, with or without a plan."""
            if not question:
                return None
            if self.ports.clarification_resolved_by_gate(state, agent_specs, question):
                writer(self.ports.trace_event(
                    "planner_duplicate_clarification_suppressed",
                    state["run_id"],
                    question=question,
                    confirmed_context_keys=sorted(self.ports.confirmed_gate_context_keys(state)),
                    message="The planner repeated a question about values already confirmed through a buyer gate; keeping the saved values.",
                ))
                return None
            gate_step_ids = self.ports.confirmation_gate_step_ids(candidate_steps, agent_specs, question)
            if gate_step_ids:
                writer(self.ports.trace_event(
                    "planner_question_deferred_to_input_gate",
                    state["run_id"],
                    question=question,
                    gate_step_ids=gate_step_ids,
                    message="The selected confirmation gate will collect the required details; deferring the free-text question.",
                ))
                return None
            return question

        def replan_no_new_work_update(reused_step_ids: list[str]) -> dict[str, Any]:
            assessment = state.get("outcome_assessment", {}) or {}
            question = str(assessment.get("question") or "").strip()
            if not question:
                reason = str(assessment.get("reason") or "The completed agent work does not verify every completion criterion.").strip()
                question = (
                    f"I completed the available agent work, but cannot confirm the goal is met: {reason} "
                    "What evidence or buyer decision would resolve this specific gap?"
                )
            writer(self.ports.trace_event(
                "workflow_replan_no_new_work",
                state["run_id"],
                reused_step_ids=reused_step_ids,
                completion_criteria=completion_criteria,
                outcome_reason=assessment.get("reason"),
                outcome_question=question,
                message="The replan found no new executable agent work; surfacing the outcome reviewer's specific unresolved evidence or decision instead of asking for generic direction.",
            ))
            return clarification_update(question, origin="outcome")

        def validate_candidate_plan(candidate: WorkflowPlan) -> tuple[list[dict[str, Any]], list[str], set[str]]:
            """Validate a plan and identify only the completed results it explicitly invalidates."""
            revisit_roots = set(candidate.revisit_step_ids or [])
            if revisit_roots and not is_replan:
                raise ValueError("revisit_step_ids can only be used when revising an existing workflow")
            # Outcome-selected steps have already had their generations advanced
            # by prepare_replan; they are pending work, not completed results to
            # invalidate a second time.
            revisit_roots -= set(state.get("replan_step_ids", []) or [])
            previous_by_id = {step.get("step_id"): step for step in previous_plan if step.get("step_id")}
            unknown_revisits = revisit_roots - completed_ids
            if unknown_revisits:
                raise ValueError(
                    "The planner marked incomplete or unknown steps for completed-result revisit: "
                    + ", ".join(sorted(unknown_revisits))
                )
            proposed_ids = {step.step_id for step in candidate.steps}
            omitted_revisits = revisit_roots - proposed_ids
            if omitted_revisits:
                raise ValueError(
                    "Every step in revisit_step_ids must also appear in steps: "
                    + ", ".join(sorted(omitted_revisits))
                )
            protected_gates = {
                step_id for step_id in revisit_roots
                if ((previous_by_id.get(step_id, {}).get("agent") or {}).get("input_gate_schema") or {}).get("confirmation_required")
            }
            if protected_gates:
                raise ValueError(
                    "Buyer-confirmed input-gate steps cannot be revisited from free-text planning: "
                    + ", ".join(sorted(protected_gates))
                )
            invalidated = set(revisit_roots)
            changed = True
            while changed:
                changed = False
                for step in previous_plan:
                    step_id = step.get("step_id")
                    if step_id and step_id not in invalidated and set(step.get("depends_on", [])) & invalidated:
                        invalidated.add(step_id)
                        changed = True
            validation_completed_records = [
                step for step in completed_records if step.get("step_id") not in invalidated
            ]
            proposed_steps, reused_step_ids = self._prune_completed_step_repeats(
                candidate.steps,
                completed_records,
                repeat_completed_ids=invalidated,
            )
            if is_replan and not proposed_steps and reused_step_ids:
                raise ValueError(
                    "This replan only repeated completed step IDs: "
                    + ", ".join(reused_step_ids)
                    + ". Reuse their saved outputs, explicitly mark steps for revisit only when new evidence is needed, add a permitted step for a concrete gap, or ask one focused buyer question."
                )
            validated = self.ports.validate_plan(
                proposed_steps,
                agent_specs,
                state.get("context", {}),
                conversation_memory=planner_conversation_memory,
                completed_plan_steps=validation_completed_records,
                request=str(state.get("request") or ""),
                buyer_clarifications=state.get("clarification_history", []),
                allow_prior_approved_results=is_replan,
            )
            self.ports.validate_completion_coverage(validation_completed_records + validated, completion_requirements)
            return validated, reused_step_ids, invalidated

        def input_revision_update(candidate: WorkflowPlan) -> dict[str, Any] | None:
            # A model may propose reopening a registered form after buyer direction.
            # It cannot edit confirmed values. Discard this draft and collect typed
            # confirmation first, then plan against the actual revised values.
            if not is_replan or not state.get("clarification_history"):
                return None
            proposed_agents = {step.step_id: step.agent_id for step in candidate.steps}
            for record in self.ports.confirmed_gate_records(state).values():
                step_id = record["step_id"]
                if step_id in candidate.revisit_step_ids and proposed_agents.get(step_id) == record["agent_id"]:
                    writer(self.ports.trace_event(
                        "input_revision_proposed", state["run_id"], step_id=step_id,
                        input_key=record["input_key"],
                        message="Reopening the saved confirmation form before planning against changed requirements.",
                    ))
                    return {
                        "pending_input_revision": step_id,
                        "status": "revising_input",
                        "clarification_question": "",
                        "llm_usage": usage_records,
                    }
            return None

        capability_gap = self.ports.completion_capability_gap(completion_requirements, agent_specs, discovered_by_id)
        if capability_gap:
            return clarification_update(capability_gap, origin="planner_validation")

        validation_error: ValueError | None = schema_validation_error
        validated_steps: list[dict[str, Any]] = []
        revisited_step_ids: set[str] = set()
        if validation_error is None:
            try:
                plan.validate_decision_shape()
            except ValueError as error:
                validation_error = error
        if validation_error is None:
            revision = input_revision_update(plan)
            if revision:
                return revision
            clarification_question = normalize_clarification_question(clarification_question, plan.steps)
            if clarification_question:
                return clarification_update(clarification_question)
            try:
                validated_steps, reused_step_ids, revisited_step_ids = validate_candidate_plan(plan)
                if reused_step_ids:
                    writer(self.ports.trace_event(
                        "completed_steps_reused",
                        state["run_id"],
                        step_ids=reused_step_ids,
                        message="Reusing completed step results and continuing with the remaining planned work.",
                    ))
            except MissingPlanInputError as error:
                return clarification_update(str(error))
            except ValueError as error:
                validation_error = error

        if validation_error is not None:
            # Planner mistakes such as an undeclared dependency or unsupported
            # result path are corrected once against the validator feedback.
            # Invalid plans are never shown as executable or sent to agents.
            writer(self.ports.trace_event(
                "planner_validation_retry",
                state["run_id"],
                error_type=type(validation_error).__name__,
                error_message=str(validation_error)[:4000],
                message="The drafted workflow did not match the registered agent contracts; asking the planner to correct it.",
            ))
            repair_payload = {
                **payload,
                "rejected_plan": structured.get("parsed") if schema_validation_error else plan.model_dump(mode="json"),
                "plan_validation_feedback": str(validation_error)[:4000],
            }
            if not is_replan and not plan.steps and not clarification_question:
                repair_payload["plan_validation_feedback"] = (
                    f"{repair_payload['plan_validation_feedback']} This is planning_phase=initial_plan, so it is a new run for the current request. "
                    "The prior completed conversation turn is context only and does not satisfy this run. Return an executable plan from the registered agent catalog, "
                    "or ask one focused question only if a required input is actually missing."
                )
            repair_messages = [
                ("system", system_prompt),
                ("human", json.dumps(repair_payload, ensure_ascii=False, default=str, separators=(",", ":"))),
            ]
            repair_call_id = str(uuid.uuid4())
            repair_started = perf_counter()
            writer(self.ports.trace_event(
                "planner_repair_started",
                state["run_id"],
                call_id=repair_call_id,
                provider=provider,
                model=model_name,
                request=repair_payload,
                prompt=[{"role": role, "content": content} for role, content in repair_messages],
                message=f"Asking {provider}/{model_name} to repair the workflow against validator feedback.",
            ))
            repaired_structured: dict[str, Any] | None = None
            try:
                repaired_structured = await planner.ainvoke(repair_messages)
                if not isinstance(repaired_structured, dict):
                    raise ValueError(
                        f"Planner repair returned no structured result (received {type(repaired_structured).__name__})."
                    )
                if repaired_structured.get("parsing_error"):
                    raise ValueError(str(repaired_structured["parsing_error"]))
                repaired_plan = repaired_structured.get("parsed")
                if not isinstance(repaired_plan, WorkflowPlan):
                    repaired_plan = WorkflowPlan.model_validate(repaired_plan)
            except Exception as error:
                repair_raw = repaired_structured.get("raw") if isinstance(repaired_structured, dict) else None
                repair_duration = round((perf_counter() - repair_started) * 1000, 1)
                repair_usage = self.ports.usage_with_cost(repair_raw, model_config)
                writer(self.ports.trace_event(
                    "planner_repair_failed",
                    state["run_id"],
                    call_id=repair_call_id,
                    provider=provider,
                    model=model_name,
                    duration_ms=repair_duration,
                    response=self.ports.raw_message_details(repair_raw),
                    usage=repair_usage,
                    error_type=type(error).__name__,
                    error_message=str(error)[:4000],
                    message=f"Planner repair failed ({type(error).__name__}).",
                ))
                if isinstance(error, (ValueError, TypeError)):
                    usage_records.append({"call_id": repair_call_id, "provider": provider,
                                          "model": model_name, "duration_ms": repair_duration, "usage": repair_usage})
                    return clarification_update(
                        "I couldn't create an executable workflow after one automatic repair. Your request and confirmed requirements are saved; retry planning or stop this request.",
                        origin="planner_validation",
                    )
                raise
            repair_duration = round((perf_counter() - repair_started) * 1000, 1)
            repair_raw = repaired_structured.get("raw")
            repair_usage = self.ports.usage_with_cost(repair_raw, model_config)
            writer(self.ports.trace_event(
                "planner_repair_completed",
                state["run_id"],
                call_id=repair_call_id,
                provider=provider,
                model=model_name,
                duration_ms=repair_duration,
                response=self.ports.raw_message_details(repair_raw),
                parsed_response=repaired_plan.model_dump(mode="json"),
                usage=repair_usage,
                message="Planner returned a corrected workflow candidate.",
            ))
            usage_records.append({"call_id": repair_call_id, "provider": provider, "model": model_name, "duration_ms": repair_duration, "usage": repair_usage})
            plan = repaired_plan
            goal_statement = (
                plan.goal_statement.strip()
                if not is_replan or buyer_is_updating_scope
                else str(state.get("goal_statement") or plan.goal_statement).strip()
            )
            completion_criteria = (
                list(plan.completion_criteria)
                if not is_replan or buyer_is_updating_scope
                else list(state.get("completion_criteria") or plan.completion_criteria)
            )
            clarification_question = plan.clarification_question
            if not clarification_question and (not goal_statement or not completion_criteria):
                clarification_question = "What outcome should count as complete for this request?"
            validation_error = None
            try:
                plan.validate_decision_shape()
            except ValueError as error:
                validation_error = error
            if validation_error is None:
                revision = input_revision_update(plan)
                if revision:
                    return revision
                clarification_question = normalize_clarification_question(clarification_question, plan.steps)
                if clarification_question:
                    return clarification_update(clarification_question)
                try:
                    validated_steps, reused_step_ids, revisited_step_ids = validate_candidate_plan(plan)
                    if reused_step_ids:
                        writer(self.ports.trace_event(
                            "completed_steps_reused",
                            state["run_id"],
                            step_ids=reused_step_ids,
                            message="Reusing completed step results and continuing with the remaining planned work.",
                        ))
                    validation_error = None
                except MissingPlanInputError as error:
                    return clarification_update(str(error))
                except ValueError as error:
                    validation_error = error
            if validation_error is not None:
                if is_replan and completed_records and not plan.steps and not plan.clarification_question:
                    return replan_no_new_work_update([])
                writer(self.ports.trace_event(
                    "planner_validation_failed",
                    state["run_id"],
                    error_type=type(validation_error).__name__,
                    error_message=str(validation_error)[:4000],
                    message="The workflow still does not match the available agent contracts after one repair attempt.",
                ))
                return clarification_update(
                    "I couldn't create an executable workflow after one automatic repair. Your request and confirmed requirements are saved; no new information is needed. Retry planning to draft the workflow again, or stop this request.",
                    origin="planner_validation",
                )
        if clarification_question:
            return clarification_update(clarification_question)
        completion_criteria = self.ports.completion_criteria_with_requirements(completion_criteria, completion_requirements)
        return PlanDecision(
            plan=plan,
            goal_statement=goal_statement,
            completion_criteria=completion_criteria,
            usage_records=usage_records,
            validated_steps=validated_steps,
            revisited_step_ids=revisited_step_ids,
        )

    @staticmethod
    def _prune_completed_step_repeats(
        proposed: list[PlannedStep],
        completed_plan_steps: list[dict[str, Any]] | None = None,
        repeat_completed_ids: set[str] | None = None,
    ) -> tuple[list[PlannedStep], list[str]]:
        """Reuse completed step outputs instead of asking the model to remember not to repeat them."""
        completed_by_id = {step["step_id"]: step for step in (completed_plan_steps or []) if step.get("step_id")}
        repeatable = set(repeat_completed_ids or ())
        remaining: list[PlannedStep] = []
        reused: list[str] = []
        for step in proposed:
            completed = completed_by_id.get(step.step_id)
            if not completed:
                remaining.append(step)
                continue
            if completed.get("agent_id") != step.agent_id:
                raise ValueError(
                    f"Step {step.step_id} is already completed by {completed.get('agent_id')} and cannot be reused for {step.agent_id}"
                )
            if step.step_id in repeatable:
                remaining.append(step)
            else:
                reused.append(step.step_id)
        return remaining, reused

