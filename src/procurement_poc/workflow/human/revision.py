"""Saved-input revision routing and catalog-declared invalidation boundaries."""
from __future__ import annotations

import re
from typing import Any
import json
from copy import deepcopy

from langgraph.config import get_stream_writer
from langgraph.types import interrupt

from procurement_poc.workflow.contracts import GraphState

class WorkflowRevision:
    def _requested_input_revision(self, state: dict[str, Any], answer: str) -> str | None:
        """Recognize an explicit edit request; values still require typed confirmation."""
        text = answer.casefold()
        if re.search(r"\b(?:not|never|don't|don’t|do not)\b", text):
            return None
        if not re.search(r"\b(?:update|edit|change|revise|correct)\b", text):
            return None
        records = self._confirmed_gate_records(state)
        candidates = []
        generic = bool(re.search(r"\b(?:requirements?|inputs?|specifications?|values|parameters)\b", text))
        for key, record in records.items():
            agent = self._gate_step_agents(state).get(record["step_id"], {})
            topics = [key.replace("_", " "), *(agent.get("input_gate_schema", {}).get("clarification_topics", []))]
            if any(str(topic).casefold() in text for topic in topics) or (len(records) == 1 and generic):
                candidates.append(record["step_id"])
        return candidates[0] if len(candidates) == 1 else None

    def _input_revision_consumers(self, state: dict[str, Any], gate_step_id: str,
                                  input_key: str, revised_value: Any) -> list[str]:
        old_context = state.get("context", {})
        new_context = {**old_context, input_key: revised_value}
        missing = object()

        def at(context, path):
            value = context
            for part in path.split("."):
                if not isinstance(value, dict) or part not in value:
                    return missing
                value = value[part]
            return value

        affected = []
        for step in self._active_plan(state):
            if step["step_id"] == gate_step_id:
                continue
            references = self._references(step.get("inputs", {}))
            if step.get("for_each", ""):
                references.append(step["for_each"][5:])
            directly_related = gate_step_id in step.get("depends_on", []) or any(
                ref == "context" or ref == f"context.{input_key}" or ref.startswith(f"context.{input_key}.")
                for ref in references)
            if not directly_related:
                continue
            # Only a catalog contract may opt out of conservative invalidation.
            # Unknown agents continue to invalidate on any confirmed-input edit.
            paths = (step.get("agent", {}).get("input_schema") or {}).get("x-context-read-paths")
            if isinstance(paths, list) and paths and all(isinstance(path, str) and path for path in paths):
                if not any(at(old_context, path) != at(new_context, path) for path in paths):
                    continue
            affected.append(step["step_id"])
        return affected

    @classmethod
    def _input_revision_options(cls, state: GraphState) -> list[dict[str, str]]:
        return [
            {"step_id": record["step_id"], "input_key": key,
             "label": "Update " + key.replace("_", " ")}
            for key, record in cls._confirmed_gate_records(state).items()
        ]

    def _revise_input(self, state: GraphState) -> dict[str, Any]:
        """Reconfirm saved typed input; no agent or planner can silently change it."""
        step_id = state.get("pending_input_revision", "")
        record = next((record for record in self._confirmed_gate_records(state).values()
                       if record["step_id"] == step_id), None)
        if record is None:
            raise ValueError("Only a saved, buyer-confirmed input can be reopened")
        agent = self._gate_step_agents(state)[step_id]
        gate = agent.get("input_gate_schema") or {}
        input_key = record["input_key"]
        result = record["result"]
        schema = (
            self._confirmation_schema_with_evidence_constraints(result, gate["schema_from_result"])
            if gate.get("schema_from_result")
            else ((agent.get("input_schema") or {}).get("properties") or {}).get(input_key, {})
        )
        if not isinstance(schema, dict) or not schema:
            raise ValueError("The saved input has no pinned confirmation schema")
        writer = get_stream_writer()
        writer(self._trace_event(
            "input_revision_required", state["run_id"], step_id=step_id,
            input_key=input_key, policy_version=record["policy_version"],
            message="Review the saved values and confirm your changes. Policy limits still apply.",
        ))
        validation_error = ""
        while True:
            decision = interrupt({
                "type": "external_input", "revision": True,
                "step_id": step_id, "agent_id": record["agent_id"], "agent_name": agent["name"],
                "input_key": input_key, "input_schema": schema, "result": result,
                "proposed_value": deepcopy(state["context"][input_key]),
                "validation_error": validation_error,
                "message": validation_error or "Update your saved values, then confirm. I will replan affected work for your approval; policy limits still apply.",
            })
            if not self._decision_approved(decision):
                return {
                    "pending_input_revision": "", "status": "cancelled",
                    "workflow_resolution": "user_stopped_unfulfilled",
                    "final_answer": "I stopped this request. Your previously confirmed values are unchanged.",
                }
            patch = decision.get("context_patch") if isinstance(decision, dict) else None
            try:
                if not isinstance(patch, dict) or set(patch) != {input_key}:
                    raise ValueError(f"Resume data must include only context_patch.{input_key}")
                self._validate_json_schema_value(patch[input_key], schema, f"context.{input_key}")
            except ValueError as error:
                validation_error = str(error)
                writer(self._trace_event(
                    "input_revision_validation_failed", state["run_id"], step_id=step_id,
                    message=validation_error,
                ))
                continue
            break
        if patch[input_key] == state["context"][input_key]:
            return {
                "pending_input_revision": "", "status": "needs_clarification",
                "clarification_origin": "outcome", "clarification_replan_pending": True,
                "clarification_question": "Your confirmed values are unchanged. What new evidence or direction should I use to continue? You can also update the saved values or stop this request.",
            }
        # Recompute consumers and their descendants, keeping the policy evidence
        # and unrelated completed work. prepare_replan advances their generations.
        affected = self._input_revision_consumers(state, step_id, input_key, patch[input_key])
        writer(self._trace_event(
            "input_revision_confirmed", state["run_id"], step_id=step_id,
            input_key=input_key, policy_version=record["policy_version"],
            affected_step_ids=affected,
            message="Saved the buyer's revised values; affected results require fresh evaluation and workflow approval.",
        ))
        return {
            "context": {**state.get("context", {}), **patch},
            "pending_input_revision": "", "input_revision_review_required": True,
            "input_revision_count": int(state.get("input_revision_count", 0)) + 1,
            "clarification_history": [{"question": f"Revise {input_key}",
                                       "answer": json.dumps(patch, ensure_ascii=False)}],
            "replan_step_ids": affected, "replan_requested": True,
            "replan_reason": "buyer confirmed revised input", "status": "planning",
            "outcome_assessment": {}, "outcome_decision": "", "workflow_resolution": "",
        }

