"""Clarification responsibilities for the workflow runner."""
from __future__ import annotations

from typing import Any

from langgraph.config import get_stream_writer
from langgraph.types import interrupt

from procurement_poc.catalog.hub import RemoteAgentHub
from procurement_poc.workflow.contracts import GraphState


class WorkflowClarification:
    def _replan_budget_gate(self, state: GraphState) -> dict[str, Any]:
        writer = get_stream_writer()
        every = self._replans_per_checkpoint()
        writer(self._trace_event(
            "replan_checkpoint_required", state["run_id"],
            replan_count=state.get("replan_count", 0), checkpoint_every=every,
            message="The goal is still incomplete. Choose whether to continue replanning or stop this request.",
        ))
        decision = interrupt({
            "type": "workflow_continue",
            "message": "The goal is still incomplete. Continue planning with the available agents, or stop this request?",
            "replan_count": state.get("replan_count", 0),
        })
        if not self._decision_approved(decision):
            writer(self._trace_event(
                "workflow_stopped_by_buyer", state["run_id"],
                message="The buyer chose to stop while the requested goal was still incomplete.",
            ))
            return {
                "status": "cancelled",
                "workflow_resolution": "user_stopped_unfulfilled",
                "final_answer": "I stopped this request at your direction. The workflow had not yet verified that the requested goal was complete.",
            }
        writer(self._trace_event(
            "replan_checkpoint_approved", state["run_id"],
            message="The buyer approved another replanning cycle.",
        ))
        return {"replans_since_checkpoint": 0, "status": "planning"}

    def _clarification_gate(self, state: GraphState) -> dict[str, Any]:
        writer = get_stream_writer()
        question = state.get("clarification_question") or "What should I clarify before continuing?"
        clarification_origin = state.get("clarification_origin") or "planner"
        retry_agent_steps = self._buyer_retry_step_ids(state) if clarification_origin == "agent_failure" else []
        if retry_agent_steps:
            question = self._buyer_retry_message(state, retry_agent_steps) or question
        retry_budget_available = int(state.get("planner_context_retry_count", 0) or 0) < 2
        retry_saved_approvals = clarification_origin == "outcome" and retry_budget_available and bool(self._blocked_step_ids(state))
        can_retry_planner = (
            clarification_origin in {"planner", "planner_validation"} and retry_budget_available
        ) or retry_saved_approvals
        can_retry_with_confirmed_context = (
            clarification_origin in {"planner", "planner_validation"}
            and can_retry_planner
            and self._has_confirmed_gate_context(state)
        )
        writer(self._trace_event(
            "user_clarification_required", state["run_id"],
            question=question, origin=state.get("clarification_origin", "planner"),
            message=question,
        ))
        decision = interrupt({
            "type": "clarification",
            "question": question,
            "message": question,
            "origin": state.get("clarification_origin", "planner"),
            "can_retry_planner": can_retry_planner,
            "can_retry_agent": bool(retry_agent_steps),
            "can_retry_with_confirmed_context": can_retry_with_confirmed_context,
            "retry_saved_approvals": retry_saved_approvals,
            "input_revision_options": [] if retry_agent_steps else self._input_revision_options(state),
            "retry_message": (
                "A required approved result is missing. Check saved approvals, answer the question, or revise your confirmed inputs."
                if retry_saved_approvals else ""
            ),
        })
        if isinstance(decision, dict) and decision.get("retry_agent") and self._decision_approved(decision):
            if not retry_agent_steps:
                raise ValueError("This workflow has no safely retryable failed step awaiting buyer direction")
            return {"clarification_question": "", "clarification_origin": "", "clarification_replan_pending": True,
                    "replan_requested": True, "replan_step_ids": retry_agent_steps,
                    "replan_reason": "buyer requested retry after a technical failure", "status": "planning", "workflow_resolution": ""}
        if isinstance(decision, dict) and decision.get("revise_input_step_id") and self._decision_approved(decision):
            step_id = decision["revise_input_step_id"]
            if step_id not in {option["step_id"] for option in self._input_revision_options(state)}:
                raise ValueError("Only a saved, buyer-confirmed input can be reopened")
            return {"pending_input_revision": step_id, "status": "revising_input"}
        if (
            isinstance(decision, dict)
            and decision.get("retry_planner") is True
            and can_retry_planner
        ):
            refreshed_memory = decision.get("_trusted_conversation_memory")
            memory_update = {}
            if isinstance(refreshed_memory, dict):
                latest = refreshed_memory.get("latest")
                previous = refreshed_memory.get("previous", [])
                turns = ([latest] if isinstance(latest, dict) else []) + [
                    turn for turn in previous if isinstance(turn, dict)
                ] if isinstance(previous, list) else ([latest] if isinstance(latest, dict) else [])
                verified_receipt_count = sum(
                    1
                    for turn in turns
                    for receipt in (turn.get("approved_agent_results", []) or [])
                    if isinstance(receipt, dict) and receipt.get("approval_verified") is True
                )
                verified_receipt_count += sum(
                    1 for receipt in (refreshed_memory.get("approved_agent_results", []) or [])
                    if isinstance(receipt, dict) and receipt.get("approval_verified") is True
                )
                memory_update = {"conversation_memory": refreshed_memory}
                writer(self._trace_event(
                    "planner_retry_memory_refreshed",
                    state["run_id"],
                    verified_approval_receipt_count=verified_receipt_count,
                    message="Refreshed bounded conversation memory from the trace store before planner retry, including only verified prior approval artifacts.",
                ))
            retry_state = {**state, **memory_update}
            try:
                pinned_catalog = tuple(
                    RemoteAgentHub._parse_spec(record)
                    for record in state.get("catalog_snapshot", []) or []
                    if isinstance(record, dict)
                )
            except Exception:
                pinned_catalog = ()
            recoverable_steps = self._recoverable_approved_input_steps(retry_state, pinned_catalog)
            if recoverable_steps:
                writer(self._trace_event(
                    "approved_input_recovery_replanned",
                    state["run_id"],
                    step_ids_to_revisit=recoverable_steps,
                    message="A matching approved result is available; rebuilding the completed steps that omitted it and their dependents.",
                ))
            writer(self._trace_event(
                "planner_retry_requested",
                state["run_id"],
                retry_count=int(state.get("planner_context_retry_count", 0) or 0) + 1,
                confirmed_context_keys=sorted(self._confirmed_gate_context_keys(state)),
                recovered_step_ids=recoverable_steps,
                message=(
                    "Re-running the planner with the buyer-confirmed values already saved in this workflow."
                    if can_retry_with_confirmed_context else
                    "Re-running the planner with the saved, verified approvals and completed workflow results."
                    if retry_saved_approvals else
                    "Re-running the planner once with the current request and available context."
                ),
            ))
            return {
                **memory_update,
                "clarification_question": "",
                "clarification_origin": "",
                "clarification_replan_pending": retry_saved_approvals,
                "planner_context_retry_count": int(state.get("planner_context_retry_count", 0) or 0) + 1,
                "replan_requested": True,
                "replan_step_ids": recoverable_steps or state.get("replan_step_ids", []),
                "replan_reason": (
                    "re-evaluate the remaining workflow using buyer-confirmed context"
                    if can_retry_with_confirmed_context else
                    "rebuild the remaining workflow using saved, verified approval results"
                    if retry_saved_approvals else
                    "retry workflow planning with the current request and context"
                ),
                "status": "planning",
                "workflow_resolution": "",
            }
        if not self._decision_approved(decision):
            writer(self._trace_event(
                "workflow_stopped_by_buyer", state["run_id"],
                message="The buyer stopped the request instead of answering the clarification.",
            ))
            return {
                "status": "cancelled",
                "workflow_resolution": "user_stopped_unfulfilled",
                "final_answer": "I stopped this request at your direction before the goal was complete.",
            }
        answer = decision.get("clarification_response") or decision.get("answer") if isinstance(decision, dict) else None
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError("Provide a non-empty clarification_response to continue, or stop the request")
        history = [{"question": question, "answer": answer.strip()}]
        revision_step_id = self._requested_input_revision(state, answer)
        if revision_step_id:
            writer(self._trace_event(
                "input_revision_requested", state["run_id"], step_id=revision_step_id,
                message="Opening the saved confirmation form for the buyer's requested edit.",
            ))
            return {"pending_input_revision": revision_step_id, "status": "revising_input",
                    "clarification_history": history}
        workflow_control_acknowledgements: dict[str, int] = {}
        if state.get("clarification_origin") == "outcome":
            assessment = state.get("outcome_assessment", {}) or {}
            control_step_ids = assessment.get("workflow_control_step_ids", [])
            generations = state.get("step_generations", {}) or {}
            if isinstance(control_step_ids, list):
                workflow_control_acknowledgements = {
                    str(step_id): int(generations.get(str(step_id), 0) or 0)
                    for step_id in control_step_ids
                    if isinstance(step_id, str) and step_id
                }
            if workflow_control_acknowledgements:
                writer(self._trace_event(
                    "workflow_control_acknowledged",
                    state["run_id"],
                    step_ids=sorted(workflow_control_acknowledgements),
                    message="The buyer responded to the registered agent's unresolved-evidence question; the saved direction will be considered during replanning.",
                ))
        writer(self._trace_event(
            "user_clarification_received", state["run_id"],
            question=question, answer=answer.strip(), origin=state.get("clarification_origin", "planner"),
            message="Buyer clarification received; replanning with the updated conversation context.",
        ))
        return {
            "clarification_history": history,
            "workflow_control_acknowledgements": workflow_control_acknowledgements,
            "clarification_question": "",
            "replan_requested": True,
            "replan_reason": "buyer clarification received",
            "status": "planning",
            "workflow_resolution": "",
        }

