"""Validate catalog capabilities, graph dependencies and approval provenance."""
from __future__ import annotations

import os
import re
from typing import Any

from procurement_poc.catalog.models import AgentSpec
from procurement_poc.catalog.scope import validate_request_scope
from procurement_poc.workflow.contracts import MissingPlanInputError, PlannedStep
from procurement_poc.workflow.bindings import WorkflowBindings


class WorkflowValidation(WorkflowBindings):
    @staticmethod
    def _agent_record(agent: AgentSpec) -> dict[str, Any]:
        return {
            "agent_id": agent.agent_id,
            "name": agent.name,
            "description": agent.description,
            "tools": list(agent.tool_allowlist),
            "input_schema": agent.input_schema,
            "output_schema": agent.output_schema,
            "trust_zone": agent.trust_zone,
            "approval_after": agent.approval_after,
            "approval_after_condition": agent.approval_after_condition,
            "input_gate": agent.input_gate,
            "input_gate_schema": agent.input_gate_schema,
            "version": agent.version,
            "planner_guidance": agent.planner_guidance,
            "model_configuration": agent.model_configuration,
            "capability_status": agent.capability_status,
            "planner_enabled": agent.planner_enabled,
            "status_note": agent.status_note,
            "retry_safe": agent.retry_safe,
        }

    @classmethod
    def _normalized_request_signature(cls, value: Any) -> str:
        return " ".join(re.findall(r"[a-z0-9]+", str(value or "").casefold()))

    def _validate_plan(
        self,
        proposed: list[PlannedStep],
        catalog: tuple[AgentSpec, ...],
        context: dict[str, Any] | None = None,
        conversation_memory: dict[str, Any] | None = None,
        completed_plan_steps: list[dict[str, Any]] | None = None,
        request: str = "",
        buyer_clarifications: list[dict[str, Any]] | None = None,
        allow_prior_approved_results: bool = True,
    ) -> list[dict[str, Any]]:
        max_steps = max(1, int(os.environ.get("WORKFLOW_MAX_STEPS", "32")))
        if not proposed:
            raise ValueError("The planner returned no steps and no clarification question")
        if len(proposed) > max_steps:
            raise ValueError(f"The planned workflow exceeds the configured {max_steps}-step limit")
        agents = {agent.agent_id: agent for agent in catalog}
        unavailable = {step.agent_id for step in proposed} - set(agents)
        if unavailable:
            raise ValueError(f"The planner selected an unavailable agent: {', '.join(sorted(unavailable))}")
        completed_by_id = {step["step_id"]: step for step in (completed_plan_steps or [])}
        proposed_by_id = {step.step_id: step for step in proposed}
        if set(completed_by_id) & set(proposed_by_id):
            repeated = ", ".join(sorted(set(completed_by_id) & set(proposed_by_id)))
            raise ValueError(f"The replan repeated completed step(s): {repeated}")
        steps_by_id: dict[str, Any] = {**completed_by_id, **proposed_by_id}

        def is_approved_source(candidate: Any, expected_agent_id: str) -> bool:
            if isinstance(candidate, PlannedStep):
                candidate_agent_id = candidate.agent_id
                candidate_record: dict[str, Any] = {}
            else:
                candidate_agent_id = str(candidate.get("agent_id") or "")
                candidate_record = candidate.get("agent", {}) if isinstance(candidate, dict) else {}
            spec = agents.get(candidate_agent_id)
            approval_after = spec.approval_after if spec else bool(candidate_record.get("approval_after"))
            return candidate_agent_id == expected_agent_id and approval_after

        def verified_memory_sources(expected_agent_id: str) -> list[dict[str, str]]:
            """Return only prior same-conversation results carrying a persisted HITL receipt."""
            sources: list[dict[str, str]] = []
            if not allow_prior_approved_results:
                return sources
            current_source_spec = agents.get(expected_agent_id)
            if not current_source_spec or not current_source_spec.planner_enabled or not current_source_spec.approval_after:
                return sources
            memory = conversation_memory or {"latest": None, "previous": []}
            memory_turns: list[tuple[str, Any]] = []
            global_receipts = memory.get("approved_agent_results", [])
            if isinstance(global_receipts, list):
                memory_turns.append(("memory", {"approved_agent_results": global_receipts}))
            globally_indexed_agents = {
                str(receipt.get("agent_id") or "")
                for receipt in global_receipts
                if isinstance(receipt, dict) and receipt.get("approval_verified") is True
            } if isinstance(global_receipts, list) else set()
            if isinstance(memory.get("latest"), dict):
                memory_turns.append(("memory.latest", memory["latest"]))
            previous_turns = memory.get("previous", [])
            if isinstance(previous_turns, list):
                memory_turns.extend(
                    (f"memory.previous.{index}", turn)
                    for index, turn in enumerate(previous_turns)
                    if isinstance(turn, dict)
                )
            for turn_ref, turn in memory_turns:
                if turn_ref != "memory" and expected_agent_id in globally_indexed_agents:
                    continue
                receipts = turn.get("approved_agent_results", [])
                if not isinstance(receipts, list):
                    continue
                for receipt_index, receipt in enumerate(receipts):
                    if not isinstance(receipt, dict):
                        continue
                    if (
                        receipt.get("approval_verified") is not True
                        or str(receipt.get("agent_id") or "") != expected_agent_id
                    ):
                        continue
                    result_ref = str(receipt.get("result_ref") or "")
                    if result_ref != f"{turn_ref}.approved_agent_results.{receipt_index}.result":
                        continue
                    try:
                        result = self._resolve_reference(
                            result_ref,
                            {"request": "", "context": context or {}, "memory": memory, "outputs": {}},
                        )
                    except (KeyError, IndexError, TypeError, ValueError):
                        continue
                    if not isinstance(result, dict) or result.get("buyer_approved") is not True:
                        continue
                    source = {
                        "agent_id": expected_agent_id,
                        "result_ref": result_ref,
                        "step_id": str(receipt.get("step_id") or ""),
                        "run_id": str(receipt.get("run_id") or ""),
                        "requirement": str(receipt.get("requirement") or turn.get("requirement") or ""),
                    }
                    if not any(
                        candidate["result_ref"] == source["result_ref"]
                        and candidate["run_id"] == source["run_id"]
                        and candidate["step_id"] == source["step_id"]
                        for candidate in sources
                    ):
                        sources.append(source)
            return sources

        normalized_inputs_by_step: dict[str, dict[str, Any]] = {}
        normalized_for_each_by_step: dict[str, str | None] = {}
        approved_input_provenance_by_step: dict[str, list[dict[str, str]]] = {}
        if len(proposed_by_id) != len(proposed):
            raise ValueError("The plan contains duplicate step IDs")
        step_id_pattern = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
        for step in proposed:
            if not step_id_pattern.fullmatch(step.step_id):
                raise ValueError(f"Invalid workflow step ID: {step.step_id}")
            if step.agent_id not in agents:
                raise ValueError(f"The planner selected an unavailable agent: {step.agent_id}")
            if request:
                validate_request_scope(agents[step.agent_id].input_schema, request, agents[step.agent_id].name)
            if len(set(step.depends_on)) != len(step.depends_on):
                raise ValueError(f"Step {step.step_id} has duplicate dependencies")
            inputs = self._planned_inputs_to_dict(
                step.inputs,
                step.step_id,
                input_schema=agents[step.agent_id].input_schema,
                explicit_buyer_texts=[
                    request,
                    *[
                        str(entry.get("answer") or "")
                        for entry in (buyer_clarifications or [])
                        if isinstance(entry, dict)
                    ],
                ],
            )
            inputs = self._normalize_request_field_references(inputs)
            input_properties = (agents[step.agent_id].input_schema or {}).get("properties", {}) or {}
            for field_name, field_schema in input_properties.items():
                gate_key = field_schema.get("x-input-gate-ref") if isinstance(field_schema, dict) else None
                if gate_key:
                    gate_step_ids = [
                        candidate.step_id
                        for candidate in proposed
                        if candidate.step_id != step.step_id
                        and candidate.agent_id in agents
                        and agents[candidate.agent_id].input_gate == gate_key
                    ]
                    # The agent contract is authoritative for HITL-gated data. Canonicalize
                    # the LLM's binding and add the gate barrier instead of failing a safe plan
                    # because it referenced the right data in the wrong shape.
                    inputs[field_name] = {"$ref": f"context.{gate_key}"}
                    if gate_step_ids:
                        step.depends_on = list(dict.fromkeys([*step.depends_on, *gate_step_ids]))
                    elif not any(
                        (candidate.get("agent") or {}).get("input_gate") == gate_key
                        for candidate in (completed_plan_steps or [])
                    ):
                        raise ValueError(f"Step {step.step_id}.{field_name} requires a planned input-gate agent for context.{gate_key}")
            for field_name, field_schema in input_properties.items():
                if not isinstance(field_schema, dict):
                    continue
                conditional_agents = field_schema.get("x-required-when-agent-selected", [])
                if isinstance(conditional_agents, str):
                    conditional_agents = [conditional_agents]
                if not isinstance(conditional_agents, list):
                    conditional_agents = []
                conditional_agents = [str(value) for value in conditional_agents]
                # Older pinned catalogs may predate the explicit conditional
                # annotation. Infer the same relation from fixed schemas when
                # a selected downstream agent requires a producer output field
                # that is itself an approval-gated producer input.
                producer_outputs = (agents[step.agent_id].output_schema or {}).get("properties", {}) or {}
                if (
                    field_schema.get("x-approved-agent-ref")
                    and field_name in producer_outputs
                ):
                    for candidate in steps_by_id.values():
                        consumer_agent_id = candidate.agent_id if isinstance(candidate, PlannedStep) else str(candidate.get("agent_id") or "")
                        consumer_spec = agents.get(consumer_agent_id)
                        if not consumer_spec or consumer_agent_id == step.agent_id:
                            continue
                        consumer_schema = consumer_spec.input_schema or {}
                        consumer_required = set(consumer_schema.get("required", []) or [])
                        consumer_properties = consumer_schema.get("properties", {}) or {}
                        for consumer_field, consumer_field_schema in consumer_properties.items():
                            if (
                                consumer_field in consumer_required
                                and isinstance(consumer_field_schema, dict)
                                and consumer_field_schema.get("x-approved-agent-ref") == step.agent_id
                                and str(consumer_field_schema.get("x-approved-result-path", "")).strip(".").split(".", 1)[0] == field_name
                            ):
                                conditional_agents.append(consumer_agent_id)
                                break
                selected_agent_ids = {
                    candidate.agent_id if isinstance(candidate, PlannedStep) else str(candidate.get("agent_id") or "")
                    for candidate in steps_by_id.values()
                }
                condition_applies = bool(selected_agent_ids.intersection(str(value) for value in conditional_agents))
                if condition_applies and field_name not in inputs:
                    approved_agent_id = field_schema.get("x-approved-agent-ref")
                    if not approved_agent_id:
                        raise ValueError(
                            f"Step {step.step_id}.{field_name} is required when a dependent registered agent is selected; add the catalog-approved source for this field."
                        )
                    approved_candidates = [
                        candidate_id for candidate_id, candidate in steps_by_id.items()
                        if is_approved_source(candidate, str(approved_agent_id))
                    ]
                    prior_approved_candidates = verified_memory_sources(str(approved_agent_id))
                    expected_path = str(field_schema.get("x-approved-result-path", "")).strip(".")
                    if len(approved_candidates) == 1:
                        inputs[field_name] = {"$ref": f"steps.{approved_candidates[0]}.result" + (f".{expected_path}" if expected_path else "")}
                    elif len(approved_candidates) > 1:
                        raise ValueError(
                            f"Step {step.step_id}.{field_name} is required for the selected downstream agent; identify which approval-gated {approved_agent_id} step supplies it."
                        )
                    elif len(prior_approved_candidates) == 1:
                        prior_requirement_matches = (
                            self._normalized_request_signature(prior_approved_candidates[0].get("requirement"))
                            and self._normalized_request_signature(prior_approved_candidates[0].get("requirement"))
                            == self._normalized_request_signature(request)
                        )
                        if not prior_requirement_matches:
                            raise ValueError(
                                f"Step {step.step_id}.{field_name} needs a verified prior {approved_agent_id} result for this sourcing request. The saved approval belongs to a different or unspecified request; add the registered source work or explicitly bind a compatible same-effort approval."
                            )
                        inputs[field_name] = {"$ref": prior_approved_candidates[0]["result_ref"] + (f".{expected_path}" if expected_path else "")}
                    elif len(prior_approved_candidates) > 1:
                        matching_prior_sources = [
                            candidate for candidate in prior_approved_candidates
                            if self._normalized_request_signature(candidate.get("requirement"))
                            and self._normalized_request_signature(candidate.get("requirement"))
                            == self._normalized_request_signature(request)
                        ]
                        if matching_prior_sources:
                            inputs[field_name] = {"$ref": matching_prior_sources[0]["result_ref"] + (f".{expected_path}" if expected_path else "")}
                        else:
                            raise ValueError(
                                f"Step {step.step_id}.{field_name} is required for the selected downstream agent; identify a verified prior {approved_agent_id} approval that matches this sourcing request, or add the registered source work."
                            )
                    else:
                        raise ValueError(
                            f"Step {step.step_id}.{field_name} is required because the plan includes {', '.join(str(value) for value in conditional_agents)}. Add the registered approval-gated {approved_agent_id} source and its upstream work, or use a verified prior approval for the same request."
                        )
                approved_agent_id = field_schema.get("x-approved-agent-ref") if isinstance(field_schema, dict) else None
                if not approved_agent_id or field_name not in inputs:
                    continue
                value = inputs.get(field_name)
                reference = value.get("$ref") if isinstance(value, dict) and set(value) == {"$ref"} else None
                parts = reference.split(".") if isinstance(reference, str) else []
                approved_candidates = [
                    candidate_id for candidate_id, candidate in steps_by_id.items()
                    if is_approved_source(candidate, str(approved_agent_id))
                ]
                prior_approved_candidates = verified_memory_sources(str(approved_agent_id))
                referenced_step_id = parts[1] if len(parts) >= 2 and parts[0] == "steps" else None
                source_step_id = (
                    referenced_step_id
                    if referenced_step_id in approved_candidates
                    else None
                )
                historical_source = next((
                    candidate for candidate in prior_approved_candidates
                    if reference == candidate["result_ref"]
                    or (isinstance(reference, str) and reference.startswith(candidate["result_ref"] + "."))
                ), None)
                if source_step_id is None and historical_source is None:
                    matching_prior_sources = (
                        prior_approved_candidates
                        if isinstance(reference, str) and reference.startswith("memory.")
                        else []
                    )
                    if len(matching_prior_sources) == 1:
                        # The planner may use a stale or incomplete memory path
                        # (for example, omit the step ID). Only a unique result
                        # with a persisted approval receipt can be canonicalized.
                        historical_source = matching_prior_sources[0]
                if source_step_id is None and historical_source is None:
                    dependency_candidates = [candidate_id for candidate_id in approved_candidates if candidate_id in step.depends_on]
                    if len(dependency_candidates) == 1:
                        source_step_id = dependency_candidates[0]
                    elif len(approved_candidates) == 1:
                        source_step_id = approved_candidates[0]
                    elif not approved_candidates and not prior_approved_candidates:
                        raise ValueError(
                            f"Step {step.step_id}.{field_name} requires an approval-gated {approved_agent_id} step in this workflow or a verified buyer-approved {approved_agent_id} result from this conversation. No such source is available; add the registered source agent and its required upstream work."
                        )
                    else:
                        raise ValueError(
                            f"Step {step.step_id}.{field_name} must identify which current-workflow or verified prior approval-gated {approved_agent_id} result supplies the value"
                        )
                if historical_source is not None:
                    source_request = self._normalized_request_signature(historical_source.get("requirement"))
                    current_request = self._normalized_request_signature(request)
                    if not source_request or source_request != current_request:
                        if len(approved_candidates) == 1:
                            # Prefer a fresh in-graph approval when the historical
                            # receipt belongs to a different request.
                            source_step_id = approved_candidates[0]
                            historical_source = None
                        else:
                            raise ValueError(
                                f"Step {step.step_id}.{field_name} references a prior approved {approved_agent_id} result for a different sourcing request. "
                                "Plan fresh approved source work for the current request."
                            )
                expected_path = str(field_schema.get("x-approved-result-path", "")).strip(".")
                source_result_ref = (
                    historical_source["result_ref"]
                    if historical_source is not None
                    else f"steps.{source_step_id}.result"
                )
                required_reference = source_result_ref + (f".{expected_path}" if expected_path else "")
                if historical_source is not None:
                    try:
                        resolved_approved_value = self._resolve_reference(
                            required_reference,
                            {
                                "request": "",
                                "context": context or {},
                                "memory": conversation_memory or {"latest": None, "previous": []},
                                "outputs": {},
                            },
                        )
                    except (KeyError, IndexError, TypeError, ValueError) as error:
                        raise ValueError(
                            f"The verified prior {approved_agent_id} approval does not contain the registered result field {expected_path or '(root)'}. Re-run that registered agent or use a compatible approved result."
                        ) from error
                    minimum_items = int(field_schema.get("minItems", 0) or 0)
                    if field_schema.get("type") == "array" and minimum_items and (
                        not isinstance(resolved_approved_value, list)
                        or len(resolved_approved_value) < minimum_items
                    ):
                        raise ValueError(
                            f"The verified prior {approved_agent_id} approval does not contain at least {minimum_items} item(s) at {expected_path or '(root)'}. Add the registered source work needed to create a valid result; do not ask the buyer to repeat an already approved shortlist."
                        )
                    approved_input_provenance_by_step.setdefault(step.step_id, []).append({
                        "input_field": field_name,
                        "agent_id": str(approved_agent_id),
                        "agent_name": agents[str(approved_agent_id)].name,
                        "source_step_id": historical_source["step_id"],
                        "source_run_id": historical_source["run_id"],
                    })
                # Approved-agent fields are contract-bound data, not general
                # references. Canonicalize missing `result`, memory, stale, and
                # nested-path variants to the unique approved producer selected
                # above. A non-empty catalog path remains authoritative.
                if reference != required_reference:
                    inputs[field_name] = {"$ref": required_reference}
                if source_step_id and source_step_id not in step.depends_on:
                    step.depends_on = list(dict.fromkeys([*step.depends_on, source_step_id]))
            if step.step_id in step.depends_on or any(dependency not in steps_by_id for dependency in step.depends_on):
                raise ValueError(f"Step {step.step_id} has an invalid dependency")
            normalized_inputs_by_step[step.step_id] = inputs
            self._validate_input_schema(step.step_id, inputs, agents[step.agent_id])
            references = self._references(inputs)
            if any(reference == "memory" or reference.startswith("memory.") for reference in references):
                undeclared_fields = set(inputs) - set(input_properties)
                if undeclared_fields:
                    raise ValueError(
                        f"Step {step.step_id} may bind conversation memory only to declared agent input fields"
                    )
            for reference in references:
                self._validate_reference(reference, step, steps_by_id)
                if reference == "memory" or reference.startswith("memory."):
                    try:
                        self._resolve_reference(
                            reference,
                            {
                                "request": "",
                                "context": context or {},
                                "memory": conversation_memory or {"latest": None, "previous": []},
                                "outputs": {},
                            },
                        )
                    except (KeyError, IndexError, TypeError, ValueError) as error:
                        raise MissingPlanInputError(f"No prior conversation value is available at {reference}.") from error
                reference_parts = reference.split(".")
                if len(reference_parts) >= 3 and reference_parts[0] == "steps" and reference_parts[2] == "result":
                    source_step = steps_by_id.get(reference_parts[1])
                    if source_step:
                        source_agent = source_step.get("agent") if isinstance(source_step, dict) else self._agent_record(agents[source_step.agent_id])
                        source_agent = source_agent or {}
                        gate_config = source_agent.get("input_gate_schema") or {}
                        provisional_key = gate_config.get("proposed_value_from_result")
                        referenced_result_path = ".".join(reference_parts[3:])
                        if gate_config.get("confirmation_required") and (
                            not referenced_result_path
                            or referenced_result_path == provisional_key
                            or referenced_result_path.startswith(f"{provisional_key}.")
                        ):
                            raise ValueError(
                                f"Step {step.step_id} cannot consume provisional results from {reference_parts[1]}; "
                                f"bind buyer-confirmed context.{source_agent.get('input_gate')} instead"
                            )
                if reference.startswith("context."):
                    context_key = reference.split(".", 2)[1]
                    gate_ids = [
                        candidate.step_id for candidate in proposed
                        if candidate.step_id != step.step_id
                        and agents[candidate.agent_id].input_gate == context_key
                    ]
                    if gate_ids and not any(gate_id in step.depends_on for gate_id in gate_ids):
                        raise ValueError(
                            f"Step {step.step_id} must depend on an input-gate step before reading context.{context_key}"
                        )
                    if not gate_ids:
                        try:
                            resolved_context_value = self._resolve_reference(
                                reference,
                                {"request": "", "context": context or {}, "outputs": {}},
                            )
                        except (KeyError, IndexError, TypeError, ValueError) as error:
                            raise ValueError(
                                f"Step {step.step_id} references unavailable context path {reference}. "
                                "Use a path present in available_context, bind a producing registered step, "
                                "or ask one focused buyer question if the value truly must come from the buyer."
                            ) from error
                        for field_name, field_value in inputs.items():
                            if field_value != {"$ref": reference}:
                                continue
                            field_schema = ((agents[step.agent_id].input_schema or {}).get("properties", {}) or {}).get(field_name, {})
                            minimum = int(field_schema.get("minItems", 0) or 0)
                            if field_schema.get("type") == "array" and minimum and isinstance(resolved_context_value, list) and len(resolved_context_value) < minimum:
                                raise MissingPlanInputError(str(field_schema.get("description") or f"Provide at least {minimum} {field_name} item(s)."))
            if not step.for_each and self._contains_item_binding(inputs):
                raise ValueError(f"Step {step.step_id} binds a fan-out item without declaring for_each")
            normalized_for_each = step.for_each
            if normalized_for_each:
                if agents[step.agent_id].input_gate or agents[step.agent_id].approval_after:
                    raise ValueError(
                        f"Step {step.step_id} cannot fan out an agent with a human gate. "
                        "Plan individual gated steps, or collect worker results in a separate approval-gated agent."
                    )
                # The planner schema describes a reference path. Canonicalize an
                # otherwise unambiguous missing `$ref:` prefix, then validate the
                # path against actual context/output data below. Never invent a
                # source value as part of this normalization.
                if (
                    not normalized_for_each.startswith("$ref:")
                    and normalized_for_each.startswith(("context.", "steps.", "memory."))
                ):
                    normalized_for_each = f"$ref:{normalized_for_each}"
                if not normalized_for_each.startswith("$ref:"):
                    raise ValueError(f"Step {step.step_id}.for_each must use a $ref path")
                for_each_reference = self._normalize_request_field_reference(normalized_for_each[5:])
                for_each_reference = self._canonical_fanout_reference(
                    for_each_reference, step, agents, steps_by_id, context or {})
                normalized_for_each = f"$ref:{for_each_reference}"
                normalized_for_each_by_step[step.step_id] = normalized_for_each
                self._validate_reference(for_each_reference, step, steps_by_id)
                if for_each_reference.startswith("context."):
                    context_key = for_each_reference.split(".", 2)[1]
                    gate_ids = [
                        candidate.step_id for candidate in proposed
                        if candidate.step_id != step.step_id
                        and agents[candidate.agent_id].input_gate == context_key
                    ]
                    if gate_ids and not any(gate_id in step.depends_on for gate_id in gate_ids):
                        raise ValueError(
                            f"Step {step.step_id} must depend on an input-gate step before fan-out over context.{context_key}"
                        )
                    if not gate_ids:
                        try:
                            source_items = self._resolve_reference(
                                for_each_reference,
                                {"request": "", "context": context or {}, "outputs": {}},
                            )
                        except (KeyError, IndexError, TypeError, ValueError) as error:
                            raise ValueError(
                                f"Step {step.step_id} fans out over unavailable context path {for_each_reference}. "
                                "Use a path present in available_context or a planned producer's result; "
                                "do not ask the buyer to provide an invented path."
                            ) from error
                        if not isinstance(source_items, list) or not source_items:
                            raise MissingPlanInputError(f"Please provide at least one item at {for_each_reference}.")
                elif for_each_reference == "memory" or for_each_reference.startswith("memory."):
                    try:
                        memory_items = self._resolve_reference(
                            for_each_reference,
                            {
                                "request": "",
                                "context": context or {},
                                "memory": conversation_memory or {"latest": None, "previous": []},
                                "outputs": {},
                            },
                        )
                    except (KeyError, IndexError, TypeError, ValueError) as error:
                        raise MissingPlanInputError(f"No prior conversation value is available at {for_each_reference}.") from error
                    if not isinstance(memory_items, list) or not memory_items:
                        raise MissingPlanInputError(f"Please provide a non-empty list at {for_each_reference} before fan-out.")
                if not self._contains_item_binding(inputs):
                    raise ValueError(f"Step {step.step_id} uses fan-out but does not bind its item")
        self._assert_acyclic(proposed)
        self._validate_binding_contracts(proposed, agents, steps_by_id, normalized_inputs_by_step,
                                         normalized_for_each_by_step, context or {}, conversation_memory or {}, request)
        normalized_steps = []
        for step in proposed:
            success_criteria = [criterion.strip() for criterion in step.success_criteria if isinstance(criterion, str) and criterion.strip()]
            if not success_criteria:
                success_criteria = [f"Return a schema-valid result that fulfills the step purpose: {step.rationale}"]
            normalized_steps.append({
                **step.model_dump(exclude={"inputs"}),
                "for_each": normalized_for_each_by_step.get(step.step_id, step.for_each),
                "inputs": normalized_inputs_by_step[step.step_id],
                "approved_input_provenance": approved_input_provenance_by_step.get(step.step_id, []),
                "success_criteria": success_criteria,
                "agent": self._agent_record(agents[step.agent_id]),
            })
        return normalized_steps

