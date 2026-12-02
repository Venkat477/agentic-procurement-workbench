"""Dispatch responsibilities for the workflow runner."""
from __future__ import annotations

import os
import uuid
from typing import Any

from langgraph.config import get_stream_writer
from langgraph.types import Send

from procurement_poc.workflow.contracts import GraphState, WorkerState


class WorkflowDispatch:
    def _schedule(self, state: GraphState) -> str | list[Send]:
        if state.get("status") == "cancelled":
            return "finalize"
        if self._failed_step_ids(state):
            return "outcome_review"
        completed = self._completed_step_ids(state)
        pending = [step for step in self._active_plan(state) if step["step_id"] not in completed]
        if not pending:
            return "outcome_review"
        ready = [step for step in pending if set(step.get("depends_on", [])) <= completed]
        if not ready:
            raise ValueError("The workflow has no runnable steps; check its dependencies")
        sends = [task for step in ready for task in self._sends_for_step(state, step)]
        group_id = str(uuid.uuid4())
        group_size = len(sends)
        concurrency_limit = self._max_concurrency()
        parallel_enabled = group_size > 1 and concurrency_limit > 1
        tasks: list[dict[str, Any]] = []
        tagged_sends: list[Send] = []
        for index, send in enumerate(sends):
            task_args = {
                **send.arg,
                "parallel_group_id": group_id,
                "parallel_group_size": group_size,
                "parallel_index": index + 1,
                "parallel": parallel_enabled,
                "concurrency_limit": concurrency_limit,
            }
            step = task_args.get("step", {})
            tasks.append({
                "step_id": step.get("step_id"),
                "agent_id": step.get("agent_id"),
                "agent_name": step.get("agent", {}).get("name"),
                "step_generation": task_args.get("step_generation", 0),
                "execution_wave": step.get("execution_wave"),
                "fan_out_index": task_args.get("fan_out_index"),
                "parallel_index": index + 1,
            })
            tagged_sends.append(Send(send.node, task_args))

        try:
            get_stream_writer()(self._trace_event(
                "parallel_batch_started",
                state.get("run_id", ""),
                parallel_group_id=group_id,
                parallel=parallel_enabled,
                parallel_group_size=group_size,
                parallel_dispatched_count=group_size,
                concurrency_limit=concurrency_limit,
                tasks=tasks,
                message=(
                    f"Dispatching {group_size} dependency-ready task(s) in execution wave "
                    f"{min((task.get('execution_wave') or 1 for task in tasks), default=1)}; "
                    f"the concurrency limit is {concurrency_limit}."
                ),
            ))
        except Exception:
            # The scheduler remains usable in non-streaming invoke() calls.
            pass
        return tagged_sends

    def _unapproved_input_reason(self, state: GraphState, step: dict[str, Any]) -> str | None:
        """Enforce catalog-declared approval provenance immediately before invocation."""
        agent = step.get("agent") or {}
        input_schema = agent.get("input_schema") or {}
        properties = input_schema.get("properties", {}) or {}
        required = set(input_schema.get("required", []) or [])
        bindings = step.get("inputs", {}) or {}
        graph_data = {
            "request": state.get("request", ""),
            "context": state.get("context", {}),
            "memory": state.get("conversation_memory", {"latest": None, "previous": []}),
            "outputs": state.get("outputs", {}),
        }
        plan_by_id = {candidate.get("step_id"): candidate for candidate in self._active_plan(state)}

        for field_name, field_schema in properties.items():
            if not isinstance(field_schema, dict):
                continue
            expected_agent_id = str(field_schema.get("x-approved-agent-ref") or "")
            if not expected_agent_id or (field_name not in required and field_name not in bindings):
                continue
            binding = bindings.get(field_name)
            reference = binding.get("$ref") if isinstance(binding, dict) and set(binding) == {"$ref"} else None
            parts = reference.split(".") if isinstance(reference, str) else []
            source_step_id: str | None = None
            receipt: dict[str, Any] | None = None
            source_result: Any = None
            if len(parts) >= 3 and parts[0] == "steps" and parts[2] == "result":
                source_step_id = parts[1]
                source_step = plan_by_id.get(source_step_id, {})
                source_agent_id = str(source_step.get("agent_id") or "")
                source_result = self._resolve_reference(".".join(parts[:3]), graph_data)
                current_generation = int((state.get("step_generations", {}) or {}).get(source_step_id, 0) or 0)
                approved_generation = (state.get("approval_generations", {}) or {}).get(source_step_id)
                if approved_generation is None and state.get("approvals", {}).get(source_step_id):
                    approved_generation = 0
                approval_verified = (
                    approved_generation is not None
                    and int(approved_generation) == current_generation
                    and isinstance(source_result, dict)
                    and source_result.get("buyer_approved") is True
                    and int(source_result.get("approval_generation", current_generation)) == current_generation
                )
            elif parts and parts[0] == "memory" and "approved_agent_results" in parts and "result" in parts:
                result_index = parts.index("result")
                receipt_ref = ".".join(parts[:result_index])
                result_ref = ".".join(parts[:result_index + 1])
                receipt_value = self._resolve_reference(receipt_ref, graph_data)
                receipt = receipt_value if isinstance(receipt_value, dict) else None
                source_agent_id = str((receipt or {}).get("agent_id") or "")
                source_result = self._resolve_reference(result_ref, graph_data)
                approval_verified = (
                    bool(receipt)
                    and receipt.get("approval_verified") is True
                    and isinstance(source_result, dict)
                    and source_result.get("buyer_approved") is True
                )
            else:
                source_agent_id = ""
                approval_verified = False

            if source_agent_id != expected_agent_id or not approval_verified:
                source_step = plan_by_id.get(source_step_id, {}) if source_step_id else {}
                source_name = str(
                    (source_step.get("agent") or {}).get("name")
                    or (receipt or {}).get("agent_name")
                    or expected_agent_id
                )
                evidence = ""
                if isinstance(source_result, dict):
                    evidence = str(
                        source_result.get("no_qualification_explanation")
                        or source_result.get("reason")
                        or source_result.get("message")
                        or ""
                    ).strip()
                reason = (
                    f"{source_name} has not provided a buyer-approved result required by {agent.get('name', step.get('agent_id'))}."
                )
                if evidence:
                    reason += f" {evidence[:1200]}"
                return reason
        return None

    def _sends_for_step(self, state: GraphState, step: dict[str, Any]) -> list[Send]:
        graph_data = {
            "request": state.get("request", ""),
            "context": state.get("context", {}),
            "memory": state.get("conversation_memory", {"latest": None, "previous": []}),
            "outputs": state.get("outputs", {}),
        }
        base = {
            "run_id": state.get("run_id", ""),
            "request": graph_data["request"],
            "llm_config": state.get("llm_config", {}),
            "context": graph_data["context"],
            "clarification_history": state.get("clarification_history", []),
            "outputs": graph_data["outputs"],
            "step": step,
            "step_generation": int((state.get("step_generations", {}) or {}).get(step["step_id"], 0) or 0),
            "workspace_allowed_agent_ids": state.get("workspace_allowed_agent_ids", []),
            "workspace_allowed_tool_ids": state.get("workspace_allowed_tool_ids", []),
            "tool_contract_version": ((state.get("run_manifest", {}) or {}).get("agent_tool_contract_versions", {}) or {}).get(step["agent_id"], ""),
        }
        if not step.get("for_each"):
            approval_block = self._unapproved_input_reason(state, step)
            if approval_block:
                return [Send("execute_agent", {
                    **base,
                    "inputs": {},
                    "dispatch_blocked": {"reason": approval_block},
                })]
            try:
                inputs = self._resolve_bindings(step["inputs"], graph_data)
            except (KeyError, IndexError, TypeError, ValueError) as error:
                return [Send("execute_agent", {
                    **base,
                    "inputs": {},
                    "dispatch_error": {
                        "stage": "input_binding",
                        "error_type": type(error).__name__,
                        "message": str(error)[:4000],
                    },
                })]
            return [Send("execute_agent", {**base, "inputs": inputs})]
        try:
            source = self._resolve_reference(step["for_each"][5:], graph_data)
        except (KeyError, IndexError, TypeError, ValueError) as error:
            source = None
            source_error = error
        else:
            source_error = None
        if not isinstance(source, list) or not source:
            error_message = (
                f"Fan-out source {step['for_each']} must resolve to a non-empty list"
                if source_error is None else str(source_error)
            )
            return [Send("execute_agent", {
                **base,
                "inputs": {},
                "dispatch_error": {
                    "stage": "fan_out_input",
                    "error_type": type(source_error).__name__ if source_error else "InvalidFanOutSource",
                    "message": error_message[:4000],
                },
                "fan_out_index": 0,
                "fan_out_item": None,
            })]
        max_fanout = max(1, int(os.environ.get("WORKFLOW_MAX_FANOUT", "100")))
        if len(source) > max_fanout:
            return [Send("execute_agent", {
                **base,
                "inputs": {},
                "dispatch_error": {
                    "stage": "fan_out_input",
                    "error_type": "FanOutLimitExceeded",
                    "message": f"Fan-out size {len(source)} exceeds the configured {max_fanout}-item limit",
                },
                "fan_out_index": 0,
                "fan_out_item": None,
            })]
        sends: list[Send] = []
        approval_block = self._unapproved_input_reason(state, step)
        for index, item in enumerate(source):
            if approval_block:
                sends.append(Send("execute_agent", {
                    **base,
                    "inputs": {},
                    "dispatch_blocked": {"reason": approval_block},
                    "fan_out_index": index,
                    "fan_out_item": item,
                }))
                continue
            try:
                inputs = self._resolve_bindings(step["inputs"], graph_data, item=item)
                dispatch_error = None
            except (KeyError, IndexError, TypeError, ValueError) as error:
                inputs = {}
                dispatch_error = {
                    "stage": "input_binding",
                    "error_type": type(error).__name__,
                    "message": str(error)[:4000],
                }
            sends.append(Send("execute_agent", {
                **base,
                "inputs": inputs,
                "dispatch_error": dispatch_error,
                "fan_out_index": index,
                "fan_out_item": item,
            }))
        return sends

    def _preflight_failure_update(self, task: WorkerState, stage: str, error_type: str, message: str) -> dict[str, Any]:
        """Return a failed step result for errors found before an agent is invoked."""
        step = task["step"]
        agent = step["agent"]
        generation = int(task.get("step_generation", 0) or 0)
        try:
            get_stream_writer()(self._trace_event(
                "agent_failed",
                task.get("run_id", ""),
                step_id=step["step_id"],
                agent_id=agent["agent_id"],
                agent_name=agent["name"],
                step_generation=generation,
                execution_wave=step.get("execution_wave"),
                fan_out_index=task.get("fan_out_index"),
                parallel_group_id=task.get("parallel_group_id"),
                parallel_group_size=task.get("parallel_group_size"),
                parallel_index=task.get("parallel_index"),
                parallel=bool(task.get("parallel", False)),
                concurrency_limit=task.get("concurrency_limit"),
                failure_stage=stage,
                error_type=error_type,
                error_message=message[:4000],
                latency_ms=0,
                message=f"{agent['name']} could not start because its inputs failed preflight validation.",
            ))
        except Exception:
            # Keep non-streaming invocation usable; the returned state event is
            # still persisted by LangGraph and included in the final response.
            pass
        failed_result = {
            "__execution_status__": "failed",
            "failure_stage": stage,
            "agent_id": agent["agent_id"],
            "error_type": error_type,
            "error_message": message[:4000],
            "attempts": 0,
        }
        failed_event: dict[str, Any] = {
            "step": step["step_id"],
            "agent_id": agent["agent_id"],
            "agent": agent["name"],
            "status": "failed",
            "failure_stage": stage,
            "attempts": 0,
            "error_type": error_type,
        }
        if step.get("for_each"):
            index = int(task.get("fan_out_index", 0) or 0)
            failed_event["fan_out_index"] = index
            return {
                "worker_results": {f"{step['step_id']}::g{generation}::{index:08d}": failed_result},
                "selected_agents": [agent["agent_id"]],
                "events": [failed_event],
            }
        return {
            "outputs": {step["step_id"]: {"agent_id": agent["agent_id"], "result": failed_result}},
            "completed_steps": [step["step_id"]],
            "completed_generations": {step["step_id"]: generation},
            "selected_agents": [agent["agent_id"]],
            "events": [failed_event],
        }

    def _blocked_step_update(self, task: WorkerState, reason: str) -> dict[str, Any]:
        """Persist a prerequisite block without invoking the downstream agent."""
        step = task["step"]
        agent = step["agent"]
        generation = int(task.get("step_generation", 0) or 0)
        blocked_result = {
            "__execution_status__": "blocked",
            "agent_id": agent["agent_id"],
            "reason": reason[:2000],
        }
        event: dict[str, Any] = {
            "step": step["step_id"],
            "agent_id": agent["agent_id"],
            "agent": agent["name"],
            "status": "blocked",
            "reason": reason[:2000],
        }
        try:
            get_stream_writer()(self._trace_event(
                "agent_step_blocked",
                task.get("run_id", ""),
                step_id=step["step_id"],
                agent_id=agent["agent_id"],
                agent_name=agent["name"],
                step_generation=generation,
                execution_wave=step.get("execution_wave"),
                fan_out_index=task.get("fan_out_index"),
                parallel_group_id=task.get("parallel_group_id"),
                parallel_group_size=task.get("parallel_group_size"),
                parallel_index=task.get("parallel_index"),
                parallel=bool(task.get("parallel", False)),
                concurrency_limit=task.get("concurrency_limit"),
                reason=reason[:2000],
                latency_ms=0,
                message=f"{agent['name']} was not invoked because a required buyer-approved input is unavailable.",
            ))
        except Exception:
            # Invocation is still prevented when a non-streaming caller has no writer.
            pass
        if step.get("for_each"):
            index = int(task.get("fan_out_index", 0) or 0)
            return {
                "worker_results": {f"{step['step_id']}::g{generation}::{index:08d}": blocked_result},
                "events": [{**event, "fan_out_index": index}],
            }
        return {
            "outputs": {step["step_id"]: {"agent_id": agent["agent_id"], "result": blocked_result}},
            "completed_steps": [step["step_id"]],
            "completed_generations": {step["step_id"]: generation},
            "events": [event],
        }

