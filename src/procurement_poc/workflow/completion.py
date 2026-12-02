"""Pinned, catalog-declared endpoints that a model cannot silently narrow."""
from __future__ import annotations

from copy import deepcopy
import re
from typing import Any

from procurement_poc.catalog.scope import request_in_scope


class WorkflowCompletion:
    @staticmethod
    def _request_completion_requirements(state, catalog) -> list[dict[str, Any]]:
        if "completion_requirements" in state:
            requirements = deepcopy(state["completion_requirements"])
        else:
            requirements = WorkflowCompletion._matching_completion_requirements(state, catalog)
        # Keep the pinned endpoint criterion, but expose only compatible ways to meet it.
        # Unknown/unavailable endpoints remain explicit capability gaps, never disappear.
        by_id = {agent.agent_id: agent for agent in catalog}
        for rule in requirements:
            choices = rule.get('agent_ids') or [rule['agent_id']]
            applicable = [agent_id for agent_id in choices if agent_id not in by_id
                          or request_in_scope(by_id[agent_id].input_schema, state.get('request', ''))]
            if applicable:
                rule.update(agent_id=applicable[0], agent_ids=applicable)
        return requirements

    @staticmethod
    def _matching_completion_requirements(state, catalog):
        request = str(state.get("request", ""))
        requirements = {}
        for agent in catalog:
            for rule in agent.output_schema.get("x-request-completion", []):
                if (any(re.search(pattern, request, re.I) for pattern in rule["match_any"])
                        and not any(re.search(pattern, request, re.I) for pattern in rule.get("exclude_any", []))):
                    requirements[rule["id"]] = {key: deepcopy(rule[key]) for key in
                                                ("id", "agent_id", "result_field", "criterion")}
                    requirements[rule["id"]]["agent_ids"] = deepcopy(rule.get("agent_ids") or [rule["agent_id"]])
        return list(requirements.values())

    @staticmethod
    def _completion_criteria_with_requirements(criteria, requirements):
        return list(dict.fromkeys([*criteria, *(rule["criterion"] for rule in requirements)]))

    @staticmethod
    def _validate_completion_coverage(steps, requirements):
        """Reject an intermediate-only graph before it can reach plan approval."""
        selected = {step["agent_id"] for step in steps if not step.get("for_each")}
        missing = [rule for rule in requirements if not selected.intersection(rule.get("agent_ids") or [rule["agent_id"]])]
        if missing:
            raise ValueError(
                "The workflow omits required endpoint coverage: "
                + "; ".join(f"{' or '.join(rule.get('agent_ids') or [rule['agent_id']])}: {rule['criterion']}" for rule in missing)
                + ". Include each endpoint as a non-fan-out step and its registered input/approval prerequisites "
                "in this plan before requesting approval. An intermediate stage alone is not an executable plan for this request."
            )

    @staticmethod
    def _completion_capability_gap(requirements, permitted, discovered):
        allowed = {agent.agent_id for agent in permitted}
        missing = [rule.get("agent_ids") or [rule["agent_id"]] for rule in requirements
                   if not allowed.intersection(rule.get("agent_ids") or [rule["agent_id"]])]
        if not missing:
            return None
        names = [" or ".join(discovered[agent_id].name if agent_id in discovered else agent_id for agent_id in group) for group in missing]
        return (
            "The full requested workflow cannot be planned because the following required capabilities "
            "are unavailable in this workspace: " + ", ".join(names)
            + ". Enable or connect them before retrying planning, or stop this request."
        )

    def _completion_gaps(self, state: dict[str, Any]) -> list[dict[str, Any]]:
        outputs = self._current_outputs(state)
        gaps = []
        for rule in state.get("completion_requirements", []):
            steps = [step for step in self._active_plan(state) if step.get("agent_id") in (rule.get("agent_ids") or [rule["agent_id"]])]
            complete = []
            for step in steps:
                output = outputs.get(step["step_id"], {})
                result = output.get("result")
                value = result
                for part in rule["result_field"].split("."):
                    value = value.get(part) if isinstance(value, dict) else None
                complete.append(value is True)
            if not steps or not all(complete):
                gaps.append({**rule, "step_ids": [step["step_id"] for step in steps],
                             "completed_without_proof": any(step["step_id"] in outputs and not passed
                                                            for step, passed in zip(steps, complete))})
        return gaps

    def _enforce_completion_requirements(self, state, assessment):
        gaps = self._completion_gaps(state)
        # Existing failures and unresolved signals retain their focused recovery
        # questions. Acknowledging one cannot substitute for endpoint evidence.
        if not gaps or assessment.decision == "ask_user" or self._failed_step_ids(state) or self._blocked_step_ids(state):
            return assessment
        available = {agent["agent_id"] for agent in state.get("catalog_snapshot", []) if agent.get("planner_enabled", True)}
        unavailable = [rule for rule in gaps if not available.intersection(rule.get("agent_ids") or [rule["agent_id"]])]
        unproven = [rule for rule in gaps if rule["completed_without_proof"]]
        if unavailable or unproven:
            assessment.decision = "ask_user"
            assessment.reason = "The required workflow endpoint is not evidenced: " + " ".join(rule["criterion"] for rule in gaps)
            assessment.question = (
                "A required capability is unavailable in this workspace. Connect or enable it before continuing, or stop this request."
                if unavailable else
                "The attempted action has incomplete confirmation. Reconcile its receipts before deciding whether to retry; the workflow remains open."
            )
        elif assessment.decision == "complete":
            pending = self._pending_completion_steps(state)
            assessment.decision = "continue" if pending else "replan"
            assessment.reason = (
                "Continue the approved remaining work to reach the required endpoint. " if pending else
                "The current stage is complete, but the requested workflow remains open. Plan the missing endpoint and its prerequisites; reuse completed results and approvals. "
            ) + " ".join(rule["criterion"] for rule in gaps)
            assessment.question = None
        else:
            return assessment
        assessment.step_ids_to_revisit = []
        return assessment

    def _pending_completion_steps(self, state):
        completed = self._completed_step_ids(state)
        return [step for step in self._active_plan(state) if step["step_id"] not in completed]
