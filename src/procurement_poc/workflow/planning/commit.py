"""Publish the validated plan, execution waves and pinned run manifest."""
from __future__ import annotations

import json
import hashlib
import os
from typing import Any

from procurement_poc.runtime_identity import BUILD_ID
from procurement_poc.workflow.contracts import GraphState
from procurement_poc.workflow.planning.contracts import PlanningContext, PlanDecision


from .ports import CommitPorts


class PlanningCommit:
    def __init__(self, ports: CommitPorts) -> None:
        self.ports = ports

    def _commit_planner_decision(self, state: GraphState, context: PlanningContext, decision: PlanDecision, writer) -> dict[str, Any]:
        is_replan = context.is_replan
        agent_specs = context.agent_specs
        catalog = context.catalog
        completion_requirements = context.completion_requirements
        permitted_tool_ids = context.permitted_tool_ids
        completed_ids = context.completed_ids
        previous_plan = context.previous_plan
        completed_records = context.completed_records
        plan = decision.plan
        goal_statement = decision.goal_statement
        completion_criteria = decision.completion_criteria
        usage_records = decision.usage_records
        validated_steps = decision.validated_steps
        revisited_step_ids = decision.revisited_step_ids
        revisit_generation_updates: dict[str, int] = {}
        if revisited_step_ids:
            completed_records = [
                step for step in completed_records if step.get("step_id") not in revisited_step_ids
            ]
            completed_ids.difference_update(revisited_step_ids)
            previous_generations = state.get("step_generations", {}) or {}
            revisit_generation_updates = {
                step_id: int(previous_generations.get(step_id, 0) or 0) + 1
                for step_id in revisited_step_ids
            }
            writer(self.ports.trace_event(
                "workflow_steps_revisited",
                state["run_id"],
                step_ids=sorted(revisited_step_ids),
                message="The buyer's updated goal requires fresh evidence; only affected completed steps and their dependents were invalidated.",
            ))
        steps = completed_records + validated_steps
        graph_changed = False
        if is_replan:
            old_pending = [step for step in previous_plan if step.get("step_id") not in completed_ids]
            graph_changed = [self.ports.plan_projection(step) for step in old_pending] != [
                self.ports.plan_projection(step) for step in validated_steps
            ]
            graph_changed = graph_changed or bool(state.get("input_revision_review_required"))
            graph_changed = graph_changed or any(
                step.get("step_id") in set(state.get("replan_step_ids", [])) | revisited_step_ids
                and not (step.get("agent") or {}).get("retry_safe")
                for step in previous_plan
            )
        execution_waves = self.ports.execution_waves(steps, completed_ids)
        completed_wave_offset = max(
            (int(step.get("execution_wave", 0) or 0) for step in completed_records),
            default=0,
        )
        if completed_wave_offset:
            for wave in execution_waves:
                wave["wave"] += completed_wave_offset
            wave_by_step = {step_id: wave["wave"] for wave in execution_waves for step_id in wave["step_ids"]}
            for step in validated_steps:
                if step["step_id"] in wave_by_step:
                    step["execution_wave"] = wave_by_step[step["step_id"]]
        for wave in execution_waves:
            for step_id in wave["step_ids"]:
                next(step for step in steps if step["step_id"] == step_id)["execution_wave"] = wave["wave"]
        catalog_version = hashlib.sha256(json.dumps(catalog, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str).encode()).hexdigest()[:16]
        workflow_payload = [{key: step.get(key) for key in ("step_id", "agent_id", "depends_on", "inputs", "for_each", "approved_input_provenance")} for step in steps]
        workflow_version = hashlib.sha256(json.dumps(workflow_payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str).encode()).hexdigest()[:16]
        selected_agent_ids = sorted({step["agent_id"] for step in steps})
        selected_agents = {agent.agent_id: agent for agent in agent_specs if agent.agent_id in selected_agent_ids}
        policy_versions: dict[str, str] = {}
        for agent_id, agent in selected_agents.items():
            gate = agent.input_gate_schema or {}
            if gate.get("confirmation_required"):
                version = str(gate.get("policy_version") or os.environ.get("WORKFLOW_POLICY_VERSION") or os.environ.get("PROCUREMENT_POLICY_VERSION", "")).strip()
                if not version:
                    raise ValueError(f"Agent {agent_id} must declare a policy_version before a buyer can confirm its requirements")
                policy_versions[agent_id] = version
        selected_tools = [
            {"agent_id": agent_id, "tools": list(selected_agents[agent_id].tool_allowlist)}
            for agent_id in selected_agent_ids
        ]
        agent_versions = {
            agent_id: selected_agents[agent_id].version or hashlib.sha256(
                json.dumps(self.ports.agent_record(selected_agents[agent_id]), sort_keys=True, separators=(",", ":"), default=str).encode()
            ).hexdigest()[:16]
            for agent_id in selected_agent_ids
        }
        tool_contract_version = hashlib.sha256(
            json.dumps(selected_tools, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str).encode()
        ).hexdigest()[:16]
        agent_tool_contract_versions = {
            agent_id: hashlib.sha256(
                json.dumps(list(selected_agents[agent_id].tool_allowlist), sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str).encode()
            ).hexdigest()[:16]
            for agent_id in selected_agent_ids
        }
        run_manifest = {
            "origin_build_id": state.get("run_manifest", {}).get("origin_build_id", BUILD_ID),
            "planning_build_id": BUILD_ID,
            "catalog_version": catalog_version,
            "workflow_version": workflow_version,
            "policy_version": next(iter(policy_versions.values())) if len(policy_versions) == 1 else ("multiple" if policy_versions else state.get("policy_version", "unversioned")),
            "policy_versions": policy_versions,
            "agent_versions": agent_versions,
            "tool_contract_version": tool_contract_version,
            "agent_tool_contract_versions": agent_tool_contract_versions,
            "allowed_agent_ids": sorted(agent.agent_id for agent in agent_specs),
            "allowed_tool_ids": permitted_tool_ids,
            "selected_agent_ids": selected_agent_ids,
            "completion_requirements": completion_requirements,
            "tool_policy_version": (state.get("run_manifest", {}).get("tool_policy_version") if is_replan else None)
                or os.environ.get("WORKFLOW_TOOL_POLICY_VERSION") or os.environ.get("PROCUREMENT_TOOL_POLICY_VERSION", "local-demo-tool-policy-v1"),
        }
        writer(self.ports.trace_event(
            "workflow_planned",
            state["run_id"],
            plan_summary=plan.plan_summary,
            goal_statement=goal_statement,
            completion_criteria=completion_criteria,
            run_manifest=run_manifest,
            execution_waves=execution_waves,
            replan=is_replan,
            graph_changed=graph_changed,
            steps=[{
                "step_id": step["step_id"],
                "agent_id": step["agent_id"],
                "agent_name": step["agent"]["name"],
                "depends_on": step["depends_on"],
                "for_each": step["for_each"],
                "execution_wave": step["execution_wave"],
                "rationale": step["rationale"],
                "success_criteria": step.get("success_criteria", []),
                "approved_input_provenance": step.get("approved_input_provenance", []),
            } for step in steps],
            message=(
                f"The model selected {len(validated_steps)} remaining agent step(s) across {len(execution_waves)} execution wave(s); "
                f"independent work will run concurrently, with up to {self.ports.max_concurrency()} tasks at once."
            ),
        ))
        if is_replan:
            replan_reason = state.get("replan_reason", "the latest workflow outcome")
            replan_message = (
                f"Replanning for {replan_reason} changed the graph; buyer review is required before execution."
                if graph_changed else
                f"Replanning for {replan_reason} kept the approved graph; execution can continue."
            )
            writer(self.ports.trace_event(
                "workflow_replanned",
                state["run_id"],
                graph_changed=graph_changed,
                replan_reason=state.get("replan_reason", ""),
                prior_pending_step_count=len([step for step in previous_plan if step.get("step_id") not in completed_ids]),
                new_pending_step_count=len(validated_steps),
                message=replan_message,
            ))
        return {
            "plan": steps,
            "completion_requirements": completion_requirements,
            "step_generations": revisit_generation_updates,
            **({"approved_plan": steps} if is_replan and not graph_changed else {}),
            "plan_summary": plan.plan_summary,
            "goal_statement": goal_statement,
            "completion_criteria": completion_criteria,
            "execution_waves": execution_waves,
            "workspace_allowed_agent_ids": run_manifest["allowed_agent_ids"],
            "workspace_allowed_tool_ids": run_manifest["allowed_tool_ids"],
            "catalog_snapshot": catalog,
            "run_manifest": run_manifest,
            "plan_approved": bool(is_replan and not graph_changed),
            "replan_requested": False,
            "replan_reason": "",
            "replan_step_ids": [],
            "replan_review_required": bool(is_replan and graph_changed),
            "input_revision_review_required": False,
            "clarification_origin": "",
            "clarification_replan_pending": False,
            "workflow_resolution": "",
            "status": "planned",
            "events": [{"step": "planner", "status": "planned", "model": state.get("llm_config", {}).get("model", "configured-model")}],
            "llm_usage": usage_records,
        }

