"""Prepare permitted catalog, prior evidence and prompt input for planning."""
from __future__ import annotations

import os
from copy import deepcopy

from procurement_poc.catalog.hub import RemoteAgentHub
from procurement_poc.catalog.scope import request_in_scope
from procurement_poc.workflow.contracts import GraphState
from procurement_poc.workflow.prompts import PLANNING_CONTRACT
from procurement_poc.workflow.planning.contracts import PlanningContext


from .ports import ContextPorts


class PlanningContextBuilder:
    def __init__(self, ports: ContextPorts) -> None:
        self.ports = ports

    @staticmethod
    def _configured_allowlist(primary: str, legacy: str) -> set[str]:
        raw_value = os.environ.get(primary)
        if raw_value is None:
            raw_value = os.environ.get(legacy, "")
        return {value.strip() for value in raw_value.split(",") if value.strip()}

    async def _build_planning_context(self, state: GraphState, writer) -> PlanningContext:
        requested_replan = bool(state.get("replan_requested"))
        has_existing_workflow = bool(self.ports.active_plan(state)) if requested_replan else False
        is_replan = requested_replan and has_existing_workflow
        if requested_replan and not has_existing_workflow:
            writer(self.ports.trace_event(
                "planner_retry_reclassified",
                state["run_id"],
                message="This retry has no existing workflow graph, so it is being planned as a fresh initial workflow.",
            ))
        if is_replan:
            snapshot = state.get("catalog_snapshot") or []
            if not snapshot:
                raise ValueError("The run has no pinned agent catalog snapshot for replanning")
            discovered_agent_specs = tuple(RemoteAgentHub._parse_spec(record) for record in snapshot)
            requested_allowlist = set(state.get("workspace_allowed_agent_ids", []))
            requested_tool_allowlist = set(state.get("workspace_allowed_tool_ids", []))
        else:
            discovered_agent_specs = await self.ports.catalog()
            requested_allowlist = self._configured_allowlist("AGENT_HUB_ALLOWED_AGENT_IDS", "PROCUREMENT_ALLOWED_AGENT_IDS")
            requested_tool_allowlist = self._configured_allowlist("AGENT_HUB_ALLOWED_TOOL_IDS", "PROCUREMENT_ALLOWED_TOOL_IDS")
        discovered_by_id = {agent.agent_id: agent for agent in discovered_agent_specs}
        unknown_allowed = requested_allowlist - set(discovered_by_id)
        if unknown_allowed:
            raise ValueError(f"Workspace agent allowlist references unavailable agent(s): {', '.join(sorted(unknown_allowed))}")
        discovered_tool_ids = {
            str(tool if isinstance(tool, str) else tool.get("name") or tool.get("tool_id"))
            for agent in discovered_agent_specs
            for tool in agent.tool_allowlist
        }
        unknown_tools = requested_tool_allowlist - discovered_tool_ids
        if unknown_tools:
            raise ValueError(f"Workspace tool allowlist references unavailable tool(s): {', '.join(sorted(unknown_tools))}")
        agent_specs = tuple(
            agent for agent in discovered_agent_specs
            if agent.planner_enabled
            and request_in_scope(agent.input_schema, state.get('request', ''))
            and (not requested_allowlist or agent.agent_id in requested_allowlist)
            and (
                not requested_tool_allowlist
                or {
                    str(tool if isinstance(tool, str) else tool.get("name") or tool.get("tool_id"))
                    for tool in agent.tool_allowlist
                } <= requested_tool_allowlist
            )
        )
        if not agent_specs:
            raise ValueError("Workspace policy permits no planner-enabled agents")
        catalog = [self.ports.agent_record(agent) for agent in agent_specs]
        completion_requirements = self.ports.request_completion_requirements(state, discovered_agent_specs)
        permitted_tool_ids = sorted({
            str(tool if isinstance(tool, str) else tool.get("name") or tool.get("tool_id"))
            for agent in agent_specs
            for tool in agent.tool_allowlist
        })
        writer(self.ports.trace_event(
            "catalog_loaded",
            state["run_id"],
            agent_count=len(catalog),
            discovered_agent_count=len(discovered_agent_specs),
            planner_disabled_agent_ids=[agent.agent_id for agent in discovered_agent_specs if not agent.planner_enabled],
            out_of_scope_agent_ids=[agent.agent_id for agent in discovered_agent_specs if not request_in_scope(agent.input_schema, state.get('request', ''))],
            agents=[{"agent_id": agent["agent_id"], "name": agent["name"]} for agent in catalog],
            message=(
                f"Loaded {len(catalog)} planner-enabled agent(s) applicable to the current request; "
                f"excluded {sum(not agent.planner_enabled for agent in discovered_agent_specs)} prototype or disabled agent(s)."
            ),
        ))
        completed_ids = self.ports.completed_step_ids(state) if is_replan else set()
        previous_plan = list(self.ports.active_plan(state)) if is_replan else []
        if is_replan:
            known_previous_ids = {step.get("step_id") for step in previous_plan}
            for step in self.ports.recovered_confirmed_gate_steps(state, agent_specs):
                if step.get("step_id") not in known_previous_ids:
                    previous_plan.append(step)
                    known_previous_ids.add(step.get("step_id"))
        completed_records = [step for step in previous_plan if step.get("step_id") in completed_ids]
        completed_for_planner = []
        model_outputs = self.ports.model_outputs(state)
        for completed_step in completed_records:
            result = (model_outputs.get(completed_step["step_id"]) or {}).get("result")
            step_agent = completed_step.get("agent") or {}
            if (step_agent.get("input_gate_schema") or {}).get("confirmation_required"):
                summarized_result = result
            else:
                summarized_result = self.ports.context_outline(result)
            completed_for_planner.append({
                "step_id": completed_step["step_id"],
                "agent_id": completed_step.get("agent_id"),
                "agent_name": step_agent.get("name"),
                "result": summarized_result,
            })
        planner_conversation_memory = deepcopy(
            state.get("conversation_memory", {"latest": None, "previous": []})
        )
        if not is_replan or state.get("input_revision_count", 0):
            # A new workflow must not silently inherit approval authority from a
            # different run or superseded requirements. Keep ordinary turn summaries for conversational
            # context, but expose receipt-backed artifacts only during an
            # in-run replan, where the sourcing effort is already established.
            planner_conversation_memory["approved_agent_results"] = []
            previous_turns = planner_conversation_memory.get("previous", [])
            prior_turns = [planner_conversation_memory.get("latest")]
            if isinstance(previous_turns, list):
                prior_turns.extend(previous_turns)
            for turn in prior_turns:
                if isinstance(turn, dict):
                    turn["approved_agent_results"] = []
        payload = {
            "requirement": state["request"],
            "required_completion": completion_requirements,
            "available_context": self.ports.context_outline(state.get("context", {})),
            "buyer_confirmed_context": self.ports.planner_confirmed_context(state, agent_specs),
            "conversation_memory": planner_conversation_memory,
            "user_clarifications": state.get("clarification_history", []),
            "available_agents": catalog,
            "planning_phase": "replan_remaining_work" if is_replan else "initial_plan",
            "replan_reason": state.get("replan_reason", "") if is_replan else "",
            "goal_statement": state.get("goal_statement", "") if is_replan else None,
            "completion_criteria": state.get("completion_criteria", []) if is_replan else None,
            "outcome_assessment": state.get("outcome_assessment", {}) if is_replan else None,
            "steps_to_revisit": state.get("replan_step_ids", []) if is_replan else [],
            "completed_steps": completed_for_planner,
            "previous_pending_plan": [
                {key: step.get(key) for key in ("step_id", "agent_id", "depends_on", "inputs", "for_each", "rationale", "success_criteria")}
                for step in previous_plan if step.get("step_id") not in completed_ids
            ],
            "planning_contract": PLANNING_CONTRACT,
        }
        return PlanningContext(
            is_replan=is_replan,
            discovered_by_id=discovered_by_id,
            agent_specs=agent_specs,
            catalog=catalog,
            completion_requirements=completion_requirements,
            permitted_tool_ids=permitted_tool_ids,
            completed_ids=completed_ids,
            previous_plan=previous_plan,
            completed_records=completed_records,
            planner_conversation_memory=planner_conversation_memory,
            payload=payload,
        )
