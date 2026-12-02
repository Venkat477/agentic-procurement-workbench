"""Gate context responsibilities for the workflow runner."""
from __future__ import annotations

import json
import re
from typing import Any

from procurement_poc.catalog.models import AgentSpec
from procurement_poc.workflow.contracts import PlannedStep


class WorkflowGateContext:
    def _pending_clarification_gate_steps(self, state: dict[str, Any], assessment: Any) -> list[str]:
        """Hand a premature question to its approved, runnable confirmation gate.

        Gate ownership is model-declared or matched against pinned catalog topics;
        the controller has no procurement-category or question-text rules.
        """
        if (assessment.decision != "ask_user" or assessment.step_ids_to_revisit
                or not state.get("plan_approved") or self._failed_step_ids(state)
                or self._blocked_step_ids(state) or self._workflow_control_requests(state)
                or self._has_pending_human_gate(state)):
            return []
        completed = self._completed_step_ids(state)
        question_words = set(re.findall(r"[a-z0-9]+", (assessment.question or "").casefold()))
        matches = []
        for step in self._active_plan(state):
            agent = step.get("agent") or {}
            gate = agent.get("input_gate_schema") or {}
            if (step["step_id"] in completed or not set(step.get("depends_on", [])) <= completed
                    or not agent.get("input_gate") or not gate.get("confirmation_required")
                    or self._unapproved_input_reason(state, step)):
                continue
            declared = assessment.input_gate_step_id
            owns_question = step["step_id"] == declared if declared else any(
                set(re.findall(r"[a-z0-9]+", str(topic).casefold())) <= question_words
                for topic in gate.get("clarification_topics", []) if str(topic).strip()
            )
            if owns_question:
                matches.append(step["step_id"])
        return matches

    @staticmethod
    def _confirmation_gate_step_ids(
        steps: list[PlannedStep], catalog: tuple[AgentSpec, ...], question: str,
    ) -> list[str]:
        agents = {agent.agent_id: agent for agent in catalog}
        question_words = set(re.findall(r"[a-z0-9]+", question.casefold()))
        return [
            step.step_id for step in steps
            if step.agent_id in agents
            and agents[step.agent_id].input_gate
            and (agents[step.agent_id].input_gate_schema or {}).get("confirmation_required")
            and any(
                set(re.findall(r"[a-z0-9]+", str(topic).casefold())) <= question_words
                for topic in (agents[step.agent_id].input_gate_schema or {}).get("clarification_topics", [])
                if str(topic).strip()
            )
        ]

    @classmethod
    def _gate_step_agents(cls, state: dict[str, Any]) -> dict[str, dict[str, Any]]:
        """Find pinned confirmation-gate agents for planned and checkpointed output steps."""
        agents_by_id = {
            str(agent.get("agent_id")): agent
            for agent in state.get("catalog_snapshot", []) or []
            if isinstance(agent, dict) and agent.get("agent_id")
        }
        step_agents: dict[str, dict[str, Any]] = {}
        planned_records = [*(state.get("approved_plan", []) or []), *(state.get("plan", []) or [])]
        for step in planned_records:
            step_id = step.get("step_id")
            agent = step.get("agent") or agents_by_id.get(str(step.get("agent_id") or ""))
            if step_id and isinstance(agent, dict):
                step_agents[str(step_id)] = agent
        for step_id, output in (state.get("outputs", {}) or {}).items():
            if not isinstance(output, dict):
                continue
            agent = agents_by_id.get(str(output.get("agent_id") or ""))
            if agent:
                # Executed output provenance outranks a not-yet-approved candidate
                # that happens to reuse the same step ID.
                step_agents[str(step_id)] = agent
        return {
            step_id: agent for step_id, agent in step_agents.items()
            if agent.get("input_gate") and (agent.get("input_gate_schema") or {}).get("confirmation_required")
        }

    @classmethod
    def _confirmed_gate_records(cls, state: dict[str, Any]) -> dict[str, dict[str, Any]]:
        """Resolve confirmed gate provenance without tying buyer approval to a replan generation."""
        context = state.get("context", {}) or {}
        approvals = state.get("approvals", {}) or {}
        approval_generations = state.get("approval_generations", {}) or {}
        completed_generations = state.get("completed_generations", {}) or {}
        legacy_completed = set(state.get("completed_steps", []) or [])
        outputs = state.get("outputs", {}) or {}
        manifest_versions = (state.get("run_manifest", {}) or {}).get("policy_versions", {}) or {}
        recorded = state.get("confirmed_gate_inputs", {}) or {}
        confirmed: dict[str, dict[str, Any]] = {}
        for step_id, agent in cls._gate_step_agents(state).items():
            gate_key = str(agent.get("input_gate"))
            output = outputs.get(step_id) or {}
            result = output.get("result") if isinstance(output, dict) else None
            if gate_key not in context or not approvals.get(step_id) or not isinstance(result, dict):
                continue
            if output.get("agent_id") != agent.get("agent_id"):
                continue
            if cls._contains_execution_failure(result):
                continue
            finished_generation = completed_generations.get(step_id)
            if finished_generation is None and step_id in legacy_completed:
                finished_generation = 0
            if finished_generation is None:
                continue
            approved_generation = approval_generations.get(step_id)
            if approved_generation is None:
                approved_generation = 0
            # A successful confirmation remains valid when replanning increments the
            # target generation. It must still refer to the completed gate output.
            if int(approved_generation) < int(finished_generation):
                continue
            gate_schema = agent.get("input_gate_schema") or {}
            expected_policy = str(
                manifest_versions.get(str(agent.get("agent_id")))
                or gate_schema.get("policy_version")
                or ""
            ).strip()
            actual_policy = str(result.get("policy_version") or "").strip()
            if not expected_policy or not actual_policy or actual_policy != expected_policy:
                continue
            confirmation = recorded.get(step_id)
            if isinstance(confirmation, dict):
                if (
                    confirmation.get("step_id") != step_id
                    or confirmation.get("agent_id") != agent.get("agent_id")
                    or confirmation.get("input_key") != gate_key
                ):
                    continue
                recorded_policy = str(confirmation.get("policy_version") or "").strip()
                if recorded_policy != expected_policy:
                    continue
                recorded_generation = confirmation.get("generation")
                if recorded_generation is not None and int(recorded_generation) != int(approved_generation):
                    continue
            schema_from_result = gate_schema.get("schema_from_result")
            schema = result.get(schema_from_result, {}) if schema_from_result else {}
            if isinstance(schema, dict) and schema:
                try:
                    cls._validate_json_schema_value(context[gate_key], schema, f"context.{gate_key}")
                except (TypeError, ValueError):
                    continue
            unresolved_key = gate_schema.get("unresolved_fields_from_result")
            unresolved_fields = result.get(unresolved_key, []) if unresolved_key else []
            if not unresolved_fields and isinstance(schema, dict):
                # Older checkpoints pin gate contracts from before the explicit
                # mapping was added. Recover unresolved paths generically from a
                # result array whose entries are keys in the declared input schema.
                schema_fields = set((schema.get("properties") or {}).keys())
                unresolved_fields = next((
                    value for value in result.values()
                    if isinstance(value, list)
                    and value
                    and all(isinstance(item, str) and item in schema_fields for item in value)
                ), [])
            confirmed[gate_key] = {
                "step_id": step_id,
                "agent_id": str(agent.get("agent_id")),
                "input_key": gate_key,
                "policy_version": actual_policy or expected_policy,
                "completed_generation": int(finished_generation),
                "approved_generation": int(approved_generation),
                "unresolved_fields": unresolved_fields,
                "result": result,
            }
        return confirmed

    @classmethod
    def _confirmed_gate_context_keys(cls, state: dict[str, Any]) -> set[str]:
        return set(cls._confirmed_gate_records(state))

    @classmethod
    def _recovered_confirmed_gate_steps(
        cls, state: dict[str, Any], catalog: tuple[AgentSpec, ...]
    ) -> list[dict[str, Any]]:
        """Rebuild completed gate plan records when an older checkpoint dropped its plan."""
        catalog_by_id = {agent.agent_id: agent for agent in catalog}
        recovered: list[dict[str, Any]] = []
        for gate_key, record in cls._confirmed_gate_records(state).items():
            step_id = str(record["step_id"])
            agent_id = str(record["agent_id"])
            agent = catalog_by_id.get(agent_id)
            if not agent:
                continue
            recovered.append({
                "step_id": step_id,
                "agent_id": agent_id,
                "depends_on": [],
                "inputs": {},
                "for_each": None,
                "rationale": f"Reuse buyer-confirmed context.{gate_key} from the completed registered input gate.",
                "success_criteria": ["The pinned confirmation gate completed and its input remains buyer-approved."],
                "agent": cls._agent_record(agent),
            })
        return recovered

    @classmethod
    def _clarification_resolved_by_gate(
        cls, state: dict[str, Any], catalog: tuple[AgentSpec, ...], question: str
    ) -> bool:
        """Detect repeated questions about fields already supplied through a typed confirmation gate."""
        question_words = set(re.findall(r"[a-z0-9]+", question.casefold()))
        if not question_words:
            return False
        context = state.get("context", {}) or {}
        agent_specs = {agent.agent_id: agent for agent in catalog}
        for gate_key, record in cls._confirmed_gate_records(state).items():
            missing_fields = [
                str(field) for field in record.get("unresolved_fields", []) or []
                if isinstance(field, (str, int, float))
            ]
            if not missing_fields:
                continue
            confirmed_values = context.get(gate_key)
            if not isinstance(confirmed_values, dict):
                continue
            if any(
                field not in confirmed_values
                or confirmed_values[field] is None
                or confirmed_values[field] == ""
                or confirmed_values[field] == []
                or confirmed_values[field] == {}
                for field in missing_fields
            ):
                continue
            agent = agent_specs.get(str(record.get("agent_id")))
            schema = (agent.input_gate_schema or {}) if agent else {}
            descriptions = {}
            if schema.get("schema_from_result"):
                result = record.get("result") or {}
                result_schema = result.get(schema["schema_from_result"], {}) or {}
                descriptions = result_schema.get("properties", {}) if isinstance(result_schema, dict) else {}
            suffixes = {"requirement", "requirements", "specification", "specifications", "value", "values", "details"}
            for field in missing_fields:
                terms = set(re.findall(r"[a-z0-9]+", field.casefold())) - suffixes
                if terms and terms <= question_words:
                    return True
                # Some questions use the schema's descriptive wording rather than
                # its key; one distinctive field-key term is enough when all known
                # missing values are already present and validated.
                if terms and len(terms & question_words) >= 1:
                    return True
                description = descriptions.get(field, {}) if isinstance(descriptions, dict) else {}
                description_words = set(re.findall(r"[a-z0-9]+", str(description.get("description", "")).casefold()))
                distinctive = description_words - suffixes
                if len(distinctive & question_words) >= 2:
                    return True
        return False

    @classmethod
    def _recoverable_approved_input_steps(
        cls, state: dict[str, Any], catalog: tuple[AgentSpec, ...]
    ) -> list[str]:
        """Find completed ancestors that omitted an input available from a verified approval."""
        memory = state.get("conversation_memory", {}) or {}
        agent_specs = {agent.agent_id: agent for agent in catalog}
        receipt_sources: set[str] = set()
        receipt_groups: list[tuple[str, list[Any], str]] = []
        global_receipts = memory.get("approved_agent_results", [])
        if isinstance(global_receipts, list):
            receipt_groups.append(("memory", global_receipts, ""))
        for turn_name, turn in [("memory.latest", memory.get("latest")), *[
            (f"memory.previous.{index}", turn)
            for index, turn in enumerate(memory.get("previous", []) or [])
            if isinstance(turn, dict)
        ]]:
            if isinstance(turn, dict) and isinstance(turn.get("approved_agent_results"), list):
                receipt_groups.append((turn_name, turn["approved_agent_results"], str(turn.get("requirement") or "")))
        current_request_signature = cls._normalized_request_signature(state.get("request"))
        for ref_prefix, receipts, turn_requirement in receipt_groups:
            for index, receipt in enumerate(receipts):
                if not isinstance(receipt, dict) or receipt.get("approval_verified") is not True:
                    continue
                agent_id = str(receipt.get("agent_id") or "")
                source_spec = agent_specs.get(agent_id)
                result_ref = str(receipt.get("result_ref") or "")
                if (
                    not source_spec
                    or not source_spec.planner_enabled
                    or not source_spec.approval_after
                    or result_ref != f"{ref_prefix}.approved_agent_results.{index}.result"
                ):
                    continue
                try:
                    result = cls._resolve_reference(
                        result_ref,
                        {"request": state.get("request", ""), "context": state.get("context", {}), "memory": memory, "outputs": {}},
                    )
                except (KeyError, IndexError, TypeError, ValueError):
                    continue
                if isinstance(result, dict) and result.get("buyer_approved") is True:
                    source_requirement = cls._normalized_request_signature(receipt.get("requirement") or turn_requirement)
                    if source_requirement and source_requirement == current_request_signature:
                        receipt_sources.add(agent_id)
        if not receipt_sources:
            return []

        plan = cls._active_plan(state)
        plan_by_id = {str(step.get("step_id")): step for step in plan if step.get("step_id")}
        failed_ids = cls._failed_step_ids(state)
        completed_ids = cls._completed_step_ids(state)
        ancestors: set[str] = set()
        stack = [dependency for step_id in failed_ids for dependency in plan_by_id.get(step_id, {}).get("depends_on", [])]
        while stack:
            candidate_id = str(stack.pop())
            if candidate_id in ancestors or candidate_id not in plan_by_id:
                continue
            ancestors.add(candidate_id)
            stack.extend(plan_by_id[candidate_id].get("depends_on", []) or [])

        revisit: list[str] = []
        for step_id in sorted(ancestors & completed_ids):
            step = plan_by_id[step_id]
            agent = agent_specs.get(str(step.get("agent_id") or ""))
            if not agent:
                continue
            properties = (agent.input_schema or {}).get("properties", {}) or {}
            inputs = step.get("inputs", {}) or {}
            for field_name, field_schema in properties.items():
                if (
                    isinstance(field_schema, dict)
                    and str(field_schema.get("x-approved-agent-ref") or "") in receipt_sources
                    and field_name not in inputs
                ):
                    revisit.append(step_id)
                    break
        return revisit

    @classmethod
    def _planner_confirmed_context(cls, state: dict[str, Any], catalog: tuple[AgentSpec, ...]) -> dict[str, Any]:
        """Expose bounded values only for fields already confirmed at a catalog-declared HITL gate."""
        context = state.get("context", {}) or {}
        confirmed_keys = cls._confirmed_gate_context_keys(state)
        gate_keys = sorted({
            str(agent.input_gate)
            for agent in catalog
            if agent.input_gate
            and (agent.input_gate_schema or {}).get("confirmation_required")
            and str(agent.input_gate) in confirmed_keys
            and str(agent.input_gate) in context
        })
        result: dict[str, Any] = {}
        budget = 12_000
        for key in gate_keys:
            value = context[key]
            serialized = json.dumps(value, ensure_ascii=False, default=str)
            if len(serialized) <= budget:
                result[key] = {"buyer_confirmed": True, "value": value}
                budget -= len(serialized)
            else:
                result[key] = {
                    "buyer_confirmed": True,
                    "value_omitted_for_size": True,
                    "value_outline": cls._context_outline(value),
                    "note": f"The value remains available to registered agents through context.{key}; it is omitted from the planner prompt because of the context-size limit.",
                }
        return result

    @classmethod
    def _has_confirmed_gate_context(cls, state: dict[str, Any]) -> bool:
        return bool(cls._confirmed_gate_context_keys(state))

