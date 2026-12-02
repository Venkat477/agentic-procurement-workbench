"""Approvals responsibilities for the workflow runner."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

from langgraph.config import get_stream_writer
from langgraph.types import interrupt

from procurement_poc.workflow.contracts import GraphState


class WorkflowApprovals:
    def _plan_review(self, state: GraphState) -> dict[str, Any]:
        """Pause after drafting a plan so a buyer can approve before any agent executes."""
        writer = get_stream_writer()
        writer(self._trace_event(
            "plan_review_started",
            state["run_id"],
            execution_waves=state.get("execution_waves", []),
            message=(
                "The updated workflow graph is ready for buyer review before remaining agents run."
                if state.get("replan_review_required")
                else "The workflow plan is ready for human review; no agents have run yet."
            ),
        ))
        decision = interrupt({
            "type": "plan_approval",
            "replan": bool(state.get("replan_review_required")),
            "plan": state.get("plan", []),
            "execution_waves": state.get("execution_waves", []),
            "run_manifest": state.get("run_manifest", {}),
            "plan_approved": bool(state.get("plan_approved", False)),
            "plan_summary": state.get("plan_summary", ""),
            "message": (
                "Review the updated workflow graph and approve it to continue the remaining execution."
                if state.get("replan_review_required")
                else "Review the drafted workflow and approve it to start agent execution."
            ),
        })
        approved = self._decision_approved(decision)
        if not approved:
            writer(self._trace_event(
                "plan_approval_declined",
                state["run_id"],
                message=("The buyer declined the updated workflow; remaining agents will not execute."
                         if state.get("replan_review_required")
                         else "The buyer declined the drafted workflow; no agents were executed."),
            ))
            return {
                "plan_approved": False,
                "status": "cancelled",
                "events": [{"step": "plan_review", "status": "declined"}],
            }
        writer(self._trace_event(
            "plan_approval_granted",
            state["run_id"],
            message=("The buyer approved the updated workflow; remaining agent execution will continue."
                     if state.get("replan_review_required")
                     else "The buyer approved the drafted workflow; agent execution will begin."),
        ))
        return {
            "plan_approved": True,
            "approved_plan": state.get("plan", []),
            "replan_review_required": False,
            "events": [{"step": "plan_review", "status": "approved"}],
        }

    @staticmethod
    def _confirmation_schema_with_evidence_constraints(sop_result: dict[str, Any], schema_key: str = "confirmation_schema") -> dict[str, Any]:
        """Merge policy-supplied JSON Schema constraints without field-specific workflow rules."""
        schema = deepcopy(sop_result.get(schema_key) or {})
        properties = schema.get("properties", {}) or {}
        lower_bounds = {"minimum", "minLength", "minItems"}
        upper_bounds = {"maximum", "maxLength", "maxItems"}
        for item in sop_result.get("evidence", []) or []:
            if not isinstance(item, dict):
                continue
            source = str(item.get("source") or "").strip().casefold()
            constraint = item.get("schema_constraint")
            field_schema = properties.get(str(item.get("field") or ""))
            if not source or source == "request" or source.startswith("context.") or not isinstance(constraint, dict) or not isinstance(field_schema, dict):
                continue
            for key, value in constraint.items():
                if key in lower_bounds and isinstance(value, (int, float)) and not isinstance(value, bool):
                    existing = field_schema.get(key)
                    field_schema[key] = max(existing, value) if isinstance(existing, (int, float)) else value
                elif key in upper_bounds and isinstance(value, (int, float)) and not isinstance(value, bool):
                    existing = field_schema.get(key)
                    field_schema[key] = min(existing, value) if isinstance(existing, (int, float)) else value
                elif key == "enum" and isinstance(value, list):
                    existing = field_schema.get("enum")
                    field_schema["enum"] = [candidate for candidate in value if not isinstance(existing, list) or candidate in existing]
        return schema

    def _approval_gate(self, state: GraphState) -> dict[str, Any]:
        writer = get_stream_writer()
        completed = self._completed_step_ids(state)
        failed_steps = self._failed_step_ids(state)
        plan = self._active_plan(state)
        for step in plan:
            step_id = step["step_id"]
            if step_id in failed_steps or step_id in self._blocked_step_ids(state):
                continue
            current_generation = int((state.get("step_generations", {}) or {}).get(step_id, 0) or 0)
            approved_generation = (state.get("approval_generations", {}) or {}).get(step_id)
            if approved_generation is None and state.get("approvals", {}).get(step_id):
                approved_generation = 0
            if step_id not in completed or (state.get("approvals", {}).get(step_id) and approved_generation == current_generation):
                continue
            agent = step["agent"]
            input_key = agent.get("input_gate")
            prior_result = state.get("outputs", {}).get(step_id, {}).get("result", {})
            result_details = prior_result if isinstance(prior_result, dict) else {}
            if not input_key and agent.get("approval_after") and not self._approval_condition_matches(agent, prior_result):
                writer(self._trace_event(
                    "approval_not_required",
                    state["run_id"],
                    step_id=step_id,
                    agent_id=agent["agent_id"],
                    message=result_details.get("reason") or result_details.get("no_qualification_explanation") or "The registered approval condition was not met; dependent work can continue without this approval.",
                ))
                continue
            if not agent.get("approval_after") and not input_key:
                continue
            if input_key:
                gate_config = agent.get("input_gate_schema") or {}
                prior_result = state.get("outputs", {}).get(step_id, {}).get("result", {})
                if gate_config.get("confirmation_required"):
                    actual_policy_version = str(prior_result.get("policy_version") or "").strip()
                    expected_policy_version = str(
                        (state.get("run_manifest", {}).get("policy_versions", {}) or {}).get(agent["agent_id"])
                        or gate_config.get("policy_version")
                        or ""
                    ).strip()
                    if not actual_policy_version or not expected_policy_version:
                        raise ValueError(f"Policy version is missing for buyer confirmation at {agent['name']}")
                    if actual_policy_version != expected_policy_version:
                        raise ValueError(
                            f"Policy version changed during run: planned {expected_policy_version}, received {actual_policy_version}"
                        )
                    writer(self._trace_event(
                        "policy_version_verified",
                        state["run_id"],
                        step_id=step_id,
                        agent_id=agent["agent_id"],
                        policy_version=actual_policy_version,
                        message=f"Pinned policy version {actual_policy_version} matches the run manifest.",
                    ))
                if gate_config.get("schema_from_result"):
                    field_schema = prior_result.get(gate_config["schema_from_result"], {})
                else:
                    field_schema = ((agent.get("input_schema") or {}).get("properties", {}) or {}).get(input_key, {})
                field_schema = field_schema or {}
                existing_input = state.get("context", {}).get(input_key)
                if gate_config.get("confirmation_required") and gate_config.get("schema_from_result"):
                    field_schema = self._confirmation_schema_with_evidence_constraints(prior_result, gate_config["schema_from_result"])
                existing_valid = input_key in state.get("context", {}) and not gate_config.get("confirmation_required")
                if existing_valid:
                    try:
                        self._validate_json_schema_value(existing_input, field_schema, f"context.{input_key}")
                    except ValueError:
                        existing_valid = False
                if existing_valid:
                    writer(self._trace_event(
                        "external_input_available",
                        state["run_id"],
                        step_id=step_id,
                        agent_id=agent["agent_id"],
                        input_key=input_key,
                        item_count=len(existing_input) if isinstance(existing_input, list) else None,
                        message=f"Using context.{input_key} already provided with this request; continuing downstream work.",
                    ))
                    return {
                        "approvals": {step_id: True},
                        "approval_generations": {step_id: current_generation},
                        "events": [{"step": step_id, "status": "input_available", "input_key": input_key}],
                    }
                writer(self._trace_event(
                    "external_input_required",
                    state["run_id"],
                    step_id=step_id,
                    agent_id=agent["agent_id"],
                    agent_name=agent["name"],
                    input_key=input_key,
                    message=gate_config.get("description") or field_schema.get("description") or f"Provide the required input for context.{input_key} before dependent work can continue.",
                ))
                validation_error = ""
                proposed_value = prior_result.get(gate_config.get("proposed_value_from_result", "")) if gate_config.get("proposed_value_from_result") else existing_input
                while True:
                    decision = interrupt({
                        "type": "external_input",
                        "step_id": step_id,
                        "agent_id": agent["agent_id"],
                        "agent_name": agent["name"],
                        "input_key": input_key,
                        "input_schema": field_schema,
                        "result": prior_result,
                        "proposed_value": proposed_value,
                        "validation_error": validation_error,
                        "message": validation_error or gate_config.get("description") or field_schema.get("description") or f"Provide the required {input_key} data to continue.",
                    })
                    if not self._decision_approved(decision):
                        writer(self._trace_event(
                            "approval_declined", state["run_id"], step_id=step_id,
                            agent_id=agent["agent_id"], message="The buyer cancelled the workflow at its external-input gate.",
                        ))
                        return {"status": "cancelled", "events": [{"step": step_id, "status": "declined"}]}
                    patch = decision.get("context_patch") if isinstance(decision, dict) else None
                    try:
                        if not isinstance(patch, dict) or set(patch) != {input_key}:
                            raise ValueError(f"Resume data must include only context_patch.{input_key}")
                        proposed_value = patch[input_key]
                        self._validate_json_schema_value(proposed_value, field_schema, f"context.{input_key}")
                    except ValueError as error:
                        validation_error = str(error)
                        writer(self._trace_event(
                            "external_input_validation_failed", state["run_id"], step_id=step_id,
                            message=validation_error,
                        ))
                        continue
                    input_value = proposed_value
                    break
                writer(self._trace_event(
                    "external_input_received",
                    state["run_id"],
                    step_id=step_id,
                    agent_id=agent["agent_id"],
                    input_key=input_key,
                    item_count=len(input_value) if isinstance(input_value, list) else None,
                    message=f"Received buyer input for context.{input_key}; dependent agents will continue.",
                ))
                confirmed_gate_inputs = {}
                if gate_config.get("confirmation_required"):
                    confirmed_gate_inputs[step_id] = {
                        "step_id": step_id,
                        "agent_id": agent["agent_id"],
                        "input_key": input_key,
                        "policy_version": actual_policy_version,
                        "generation": current_generation,
                    }
                return {
                    "context": {**state.get("context", {}), **patch},
                    "approvals": {step_id: True},
                    "approval_generations": {step_id: current_generation},
                    "confirmed_gate_inputs": confirmed_gate_inputs,
                    "replan_requested": False,
                    "events": [{"step": step_id, "status": "input_received", "input_key": input_key}],
                }
            writer(self._trace_event(
                "approval_required",
                state["run_id"],
                step_id=step_id,
                agent_id=agent["agent_id"],
                agent_name=agent["name"],
                message=result_details.get("approval_message") or f"Approval is required before {agent['name']}'s dependent steps continue.",
            ))
            decision = interrupt({
                "type": "agent_approval",
                "step_id": step_id,
                "agent_id": agent["agent_id"],
                "agent_name": agent["name"],
                "result": prior_result,
                "message": result_details.get("approval_message") or f"Review the output from {agent['name']} before dependent steps proceed.",
            })
            approved = self._decision_approved(decision)
            if not approved:
                writer(self._trace_event("approval_declined", state["run_id"], step_id=step_id, agent_id=agent["agent_id"], message="Approval was declined; stopping dependent work."))
                return {"status": "cancelled", "events": [{"step": step_id, "status": "declined"}]}
            writer(self._trace_event("approval_granted", state["run_id"], step_id=step_id, agent_id=agent["agent_id"], message="Approval granted; continuing dependent work."))
            approved_output = state.get("outputs", {}).get(step_id, {})
            approved_result = approved_output.get("result")
            outputs_update = {}
            if isinstance(approved_result, dict):
                outputs_update[step_id] = {
                    **approved_output,
                    "result": {**approved_result, "buyer_approved": True, "approval_generation": current_generation},
                }
            return {
                "outputs": outputs_update,
                "approvals": {step_id: True},
                "approval_generations": {step_id: current_generation},
                "events": [{"step": step_id, "status": "approved"}],
            }
        return {}

