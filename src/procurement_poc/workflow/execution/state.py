"""State responsibilities for the workflow runner."""
from __future__ import annotations

import os
from typing import Any

from procurement_poc.workflow.contracts import GraphState


class WorkflowState:
    def _buyer_retry_message(self, state, step_ids):
        """Keep catalog-declared buyer explanations; never display raw exception text."""
        plan = {step['step_id']: step for step in self._active_plan(state)}
        outputs = self._current_outputs(state)
        messages = []
        for step_id in step_ids:
            agent = plan.get(step_id, {}).get('agent') or {}
            properties = (agent.get('output_schema') or {}).get('properties') or {}
            if (properties.get('reason') or {}).get('type') != 'string':
                continue
            result = (outputs.get(step_id) or {}).get('result')
            for item in result if isinstance(result, list) else [result]:
                if (isinstance(item, dict) and item.get('__execution_status__') == 'failed'
                        and item.get('requires_buyer_retry') and isinstance(item.get('reason'), str)
                        and item['reason'].strip()):
                    messages.append(item['reason'].strip()[:1600])
        return '\n\n'.join(dict.fromkeys(messages))[:3200]

    def _buyer_retry_step_ids(self, state):
        """Stop repeated safe-read failures; uncertain side effects keep their separate recovery gate."""
        failed = self._failed_step_ids(state)
        plan = {step['step_id']: step for step in self._active_plan(state)}
        if not failed or any(not (plan.get(step, {}).get('agent') or {}).get('retry_safe') for step in failed):
            return []
        def errors(value):
            if isinstance(value, dict):
                if value.get('__execution_status__') == 'failed':
                    yield value
                for child in value.values():
                    yield from errors(child)
            elif isinstance(value, list):
                for child in value:
                    yield from errors(child)
        for step in failed:
            for error in errors((self._current_outputs(state).get(step) or {}).get('result')):
                if error.get('requires_buyer_retry'):
                    return sorted(failed)
                prior = [event for event in state.get('events', []) if event.get('step') == step
                         and event.get('status') == 'failed' and event.get('error_type') == error.get('error_type')
                         and (not event.get('failure_fingerprint') or event.get('failure_fingerprint') == error.get('failure_fingerprint'))]
                generations = {event.get('step_generation', index) for index, event in enumerate(prior)}
                if len(generations) >= 2:
                    return sorted(failed)
        return []

    @staticmethod
    def _plan_projection(step: dict[str, Any]) -> dict[str, Any]:
        return {key: step.get(key) for key in ("step_id", "agent_id", "depends_on", "inputs", "for_each", "rationale", "success_criteria", "approved_input_provenance")}

    @staticmethod
    def _active_plan(state: dict[str, Any]) -> list[dict[str, Any]]:
        """Return the buyer-approved execution graph, with legacy checkpoint fallback."""
        if "approved_plan" in state:
            approved = state.get("approved_plan")
            return approved if isinstance(approved, list) else []
        return state.get("plan", []) or []

    @staticmethod
    def _execution_waves(steps: list[dict[str, Any]], completed_ids: set[str] | None = None) -> list[dict[str, Any]]:
        """Describe topological batches; every step in a batch is ready together."""
        completed = set(completed_ids or set())
        pending = {step["step_id"]: step for step in steps if step["step_id"] not in completed}
        waves: list[dict[str, Any]] = []
        while pending:
            ready = [step for step in steps if step["step_id"] in pending and set(step.get("depends_on", [])) <= completed]
            if not ready:
                raise ValueError("The workflow plan cannot be divided into executable parallel waves")
            step_ids = [step["step_id"] for step in ready]
            waves.append({
                "wave": len(waves) + 1,
                "step_ids": step_ids,
                "parallel_step_count": len(step_ids),
                "fan_out_steps": [step["step_id"] for step in ready if step.get("for_each")],
            })
            completed.update(step_ids)
            for step_id in step_ids:
                pending.pop(step_id)
        return waves

    @staticmethod
    def _max_concurrency() -> int:
        try:
            configured = int(os.environ.get("WORKFLOW_MAX_CONCURRENCY", "20"))
        except ValueError:
            configured = 20
        return max(1, min(configured, 128))

    @staticmethod
    def _approval_condition_matches(agent: dict[str, Any], result: Any) -> bool:
        condition = agent.get("approval_after_condition") or {}
        if not condition:
            return True
        field_path = str(condition.get("field") or "").strip()
        if not field_path or not isinstance(result, dict):
            return True
        value: Any = result
        for part in field_path.split("."):
            if not isinstance(value, dict) or part not in value:
                # Missing condition evidence must not remove a catalog-declared gate.
                return True
            value = value[part]
        return value == condition.get("equals", True)

    @classmethod
    def _has_pending_human_gate(cls, state: GraphState) -> bool:
        completed = cls._completed_step_ids(state)
        failed = cls._failed_step_ids(state)
        plan = cls._active_plan(state)
        for step in plan:
            step_id = step.get("step_id")
            if step_id not in completed or step_id in failed:
                continue
            agent = step.get("agent") or {}
            result = (state.get("outputs", {}).get(step_id, {}) or {}).get("result", {})
            if cls._contains_execution_block(result):
                continue
            if not agent.get("input_gate") and agent.get("approval_after") and not cls._approval_condition_matches(agent, result):
                continue
            input_key = agent.get("input_gate")
            if not agent.get("approval_after") and not input_key:
                continue
            current_generation = int((state.get("step_generations", {}) or {}).get(step_id, 0) or 0)
            approved_generation = (state.get("approval_generations", {}) or {}).get(step_id)
            if approved_generation is None and state.get("approvals", {}).get(step_id):
                approved_generation = 0
            if not state.get("approvals", {}).get(step_id) or approved_generation != current_generation:
                return True
        return False

    @classmethod
    def _completed_step_ids(cls, state: GraphState) -> set[str]:
        """Return steps completed in their current revision, with legacy checkpoint support."""
        legacy_completed = set(state.get("completed_steps", []))
        targets = state.get("step_generations", {}) or {}
        finished = state.get("completed_generations", {}) or {}
        active: set[str] = set()
        for step in cls._active_plan(state):
            step_id = step.get("step_id")
            if not step_id:
                continue
            target_generation = int(targets.get(step_id, 0) or 0)
            finished_generation = finished.get(step_id)
            if finished_generation is None and step_id in legacy_completed:
                finished_generation = 0
            if finished_generation is not None and int(finished_generation) == target_generation:
                active.add(step_id)
        # A replan may advance a confirmed input-gate step's target generation even
        # though its pinned policy output and buyer approval remain valid. Keep that
        # gate completed so its confirmed context can anchor the revised workflow.
        for record in cls._confirmed_gate_records(state).values():
            step_id = str(record["step_id"])
            output = (state.get("outputs", {}) or {}).get(step_id, {}) or {}
            if not cls._contains_execution_failure(output.get("result")):
                active.add(step_id)
        return active

    @classmethod
    def _current_outputs(cls, state: dict[str, Any]) -> dict[str, Any]:
        """Exclude superseded step results after a workflow replan."""
        completed = cls._completed_step_ids(state)
        return {
            step_id: output
            for step_id, output in (state.get("outputs", {}) or {}).items()
            if step_id in completed
        }

    @classmethod
    def _contains_execution_failure(cls, value: Any) -> bool:
        if isinstance(value, dict):
            if value.get("__execution_status__") == "failed":
                return True
            return any(cls._contains_execution_failure(child) for child in value.values())
        if isinstance(value, list):
            return any(cls._contains_execution_failure(child) for child in value)
        return False

    @classmethod
    def _contains_execution_block(cls, value: Any) -> bool:
        if isinstance(value, dict):
            if value.get("__execution_status__") == "blocked":
                return True
            return any(cls._contains_execution_block(child) for child in value.values())
        if isinstance(value, list):
            return any(cls._contains_execution_block(child) for child in value)
        return False

    @classmethod
    def _execution_block_reasons(cls, value: Any) -> list[str]:
        reasons: list[str] = []
        if isinstance(value, dict):
            if value.get("__execution_status__") == "blocked":
                reason = str(
                    value.get("reason")
                    or value.get("no_qualification_explanation")
                    or value.get("message")
                    or "A required approved result is unavailable."
                ).strip()
                if reason:
                    reasons.append(reason)
            else:
                for child in value.values():
                    reasons.extend(cls._execution_block_reasons(child))
        elif isinstance(value, list):
            for child in value:
                reasons.extend(cls._execution_block_reasons(child))
        return list(dict.fromkeys(reasons))

    @classmethod
    def _blocked_step_ids(cls, state: GraphState) -> set[str]:
        return {
            step_id
            for step_id, output in cls._current_outputs(state).items()
            if isinstance(output, dict) and cls._contains_execution_block(output.get("result"))
        }

    @classmethod
    def _workflow_control_requests(cls, state: GraphState) -> list[dict[str, Any]]:
        """Read optional, schema-declared agent signals that require buyer direction."""
        acknowledgements = state.get("workflow_control_acknowledgements", {}) or {}
        generations = state.get("step_generations", {}) or {}
        active_plan = {step.get("step_id"): step for step in cls._active_plan(state)}
        current_outputs = cls._current_outputs(state)

        def depends_on(step_id: str, ancestor_id: str) -> bool:
            pending = list((active_plan.get(step_id, {}) or {}).get("depends_on", []) or [])
            visited: set[str] = set()
            while pending:
                candidate = str(pending.pop())
                if candidate == ancestor_id:
                    return True
                if candidate in visited:
                    continue
                visited.add(candidate)
                pending.extend((active_plan.get(candidate, {}) or {}).get("depends_on", []) or [])
            return False

        def signals(step_id: str, output: Any):
            schema = ((active_plan.get(step_id, {}).get("agent") or {}).get("output_schema") or {})
            if "workflow_control" not in (schema.get("properties") or {}) or not isinstance(output, dict):
                return []
            result = output.get("result")
            items = result if isinstance(result, list) else [result]
            return [(item, item["workflow_control"]) for item in items
                    if isinstance(item, dict) and isinstance(item.get("workflow_control"), dict)]

        resolutions: dict[str, set[str]] = {}
        for resolver_step_id, resolver_output in current_outputs.items():
            for _, resolver_control in signals(resolver_step_id, resolver_output):
                if resolver_control.get("status") != "resolved":
                    continue
                resolver_agent_id = str(resolver_output.get("agent_id") or "")
                resolved_step_ids = resolver_control.get("resolves_step_ids", [])
                if not isinstance(resolved_step_ids, list):
                    continue
                for resolved_step_id in resolved_step_ids:
                    resolved_step_id = str(resolved_step_id)
                    if resolved_step_id in active_plan and depends_on(resolver_step_id, resolved_step_id):
                        resolutions.setdefault(resolved_step_id, set()).add(resolver_agent_id)

        requests: list[dict[str, Any]] = []
        completed_steps = cls._completed_step_ids(state)
        for step_id, output in current_outputs.items():
            for result, signal in signals(step_id, output):
                if signal.get("status") != "needs_buyer_input":
                    continue
                generation = int(generations.get(step_id, 0) or 0)
                if acknowledgements.get(step_id) == generation:
                    continue
                declared_resolvers = signal.get("resolvable_by_agent_ids", [])
                declared_resolvers = {
                    str(agent_id) for agent_id in declared_resolvers
                    if isinstance(agent_id, str) and agent_id
                } if isinstance(declared_resolvers, list) else set()
                if resolutions.get(step_id, set()) & declared_resolvers:
                    continue
                step = active_plan.get(step_id, {})
                approval_generation = (state.get("approval_generations", {}) or {}).get(step_id)
                if approval_generation is None and (state.get("approvals", {}) or {}).get(step_id):
                    approval_generation = 0
                if (
                    signal.get("may_be_resolved_by_approval") is True
                    and approval_generation == generation
                    and isinstance(result, dict)
                    and result.get("buyer_approved") is True
                ):
                    continue
                pending_resolvers = sorted({
                    str(candidate.get("agent_id") or "")
                    for candidate in active_plan.values()
                    if candidate.get("step_id") not in completed_steps
                    and str(candidate.get("agent_id") or "") in declared_resolvers
                    and depends_on(str(candidate.get("step_id") or ""), step_id)
                })
                requests.append({
                    "step_id": step_id,
                    "agent_id": output.get("agent_id") or step.get("agent_id"),
                    "agent_name": (step.get("agent") or {}).get("name") or output.get("agent_id"),
                    "status": signal.get("status"),
                    "reason": str(signal.get("reason") or "The agent reports an unresolved issue that needs buyer direction.")[:1600],
                    "question": str(signal.get("question") or "What would you like me to do next?")[:1200],
                    "resolvable_by_agent_ids": pending_resolvers,
                    "may_be_resolved_by_approval": signal.get("may_be_resolved_by_approval") is True,
                })
        return requests

    @classmethod
    def _failed_step_ids(cls, state: dict[str, Any]) -> set[str]:
        failed: set[str] = set()
        for step_id, output in cls._current_outputs(state).items():
            if isinstance(output, dict) and cls._contains_execution_failure(output.get("result")):
                failed.add(step_id)
        return failed

    @staticmethod
    def _replans_per_checkpoint() -> int:
        try:
            configured = int(os.environ.get("WORKFLOW_REPLAN_CHECKPOINT_EVERY", "8"))
        except ValueError:
            configured = 8
        return max(1, min(configured, 50))

    @staticmethod
    def _decision_approved(decision: Any) -> bool:
        if isinstance(decision, bool):
            return decision
        if isinstance(decision, dict):
            approved = decision.get("approved", False)
            if isinstance(approved, bool):
                return approved
            raise ValueError("Resume decision 'approved' must be a boolean")
        raise ValueError("Resume decision must be a boolean or an object with a boolean 'approved' field")

