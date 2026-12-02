"""Worker responsibilities for the workflow runner."""
from __future__ import annotations

from hashlib import sha256
from time import perf_counter
from typing import Any

from langgraph.config import get_stream_writer

from procurement_poc.integrations.model_runtime import invoke_with_model_config
from procurement_poc.catalog.scope import validate_request_scope
from procurement_poc.workflow.contracts import GraphState, WorkerState


class WorkflowWorker:
    async def _execute_agent(self, task: WorkerState) -> dict[str, Any]:
        step = task["step"]
        agent = step["agent"]
        allowed_agent_ids = set(task.get("workspace_allowed_agent_ids", []))
        if agent["agent_id"] not in allowed_agent_ids:
            raise PermissionError(f"Workspace policy does not permit agent {agent['agent_id']} in this run")
        allowed_tool_ids = set(task.get("workspace_allowed_tool_ids", []))
        bound_tool_ids = {
            str(tool if isinstance(tool, str) else tool.get("name") or tool.get("tool_id"))
            for tool in agent.get("tools", [])
        }
        if not bound_tool_ids <= allowed_tool_ids:
            raise PermissionError(
                f"Workspace policy does not permit all tools bound to agent {agent['agent_id']}: "
                f"{', '.join(sorted(bound_tool_ids - allowed_tool_ids))}"
            )
        writer = get_stream_writer()
        dispatch_blocked = task.get("dispatch_blocked")
        if isinstance(dispatch_blocked, dict):
            reason = str(dispatch_blocked.get("reason") or "A required approved result is unavailable.")
            return self._blocked_step_update(task, reason)
        dispatch_error = task.get("dispatch_error")
        if isinstance(dispatch_error, dict):
            stage = str(dispatch_error.get("stage") or "input_binding")
            error_type = str(dispatch_error.get("error_type") or "InputBindingError")
            message = str(dispatch_error.get("message") or "The agent's inputs could not be resolved.")
            writer(self._trace_event(
                "agent_contract_rejected",
                task.get("run_id", ""),
                step_id=step["step_id"],
                agent_id=agent["agent_id"],
                direction=stage,
                error_message=message,
                message=f"Could not resolve safe inputs for {agent['name']} before invocation.",
            ))
            return self._preflight_failure_update(task, stage, error_type, message)
        try:
            validate_request_scope(agent.get('input_schema') or {}, task.get('request', ''), agent['name'])
            self._validate_json_schema_value(task["inputs"], agent.get("input_schema") or {}, f"{agent['agent_id']}.inputs")
        except ValueError as error:
            writer(self._trace_event(
                "agent_contract_rejected",
                task.get("run_id", ""),
                step_id=step["step_id"],
                agent_id=agent["agent_id"],
                direction="input",
                error_message=str(error),
                message=f"Rejected invalid inputs for {agent['name']} before invocation.",
            ))
            # A binding can be structurally valid when the plan is drafted but
            # resolve to a value that fails the agent's schema at runtime (for
            # example, an optional field missing from a prior result). Treat it
            # as an unsuccessful step so the generic outcome reviewer can ask
            # the buyer or replan, rather than ending the conversation here.
            return self._preflight_failure_update(task, "input_validation", type(error).__name__, str(error))
        last_error: Exception | None = None
        llm_usage = []
        for attempt in range(self.max_retries + 1):
            started = perf_counter()
            writer(self._trace_event(
                "agent_started",
                task.get("run_id", ""),
                step_id=step["step_id"],
                agent_id=agent["agent_id"],
                agent_name=agent["name"],
                agent_version=agent.get("version"),
                tool_contract_version=task.get("tool_contract_version"),
                bound_tools=agent.get("tools", []),
                attempt=attempt + 1,
                step_generation=int(task.get("step_generation", 0) or 0),
                execution_wave=step.get("execution_wave"),
                fan_out_index=task.get("fan_out_index"),
                parallel_group_id=task.get("parallel_group_id"),
                parallel_group_size=task.get("parallel_group_size"),
                parallel_index=task.get("parallel_index"),
                parallel=bool(task.get("parallel", False)),
                concurrency_limit=task.get("concurrency_limit"),
                request=task["inputs"],
                message=f"Started {agent['name']}.",
            ))
            try:
                result = await invoke_with_model_config(
                    self.hub, agent["agent_id"], task["inputs"], str(agent.get("version") or ""),
                    str(task.get("tool_contract_version") or ""), task.get("llm_config", {}), task.get("clarification_history", []),
                    {"run_id": task.get("run_id", ""), "step_id": step["step_id"], "agent_id": agent["agent_id"]},
                    credentials=self.model_config.credentials,
                )
                result, model_calls = self._unwrap_agent_observability(result)
                llm_usage.extend(self._record_agent_model_calls(task, model_calls, writer))
                if isinstance(result, dict):
                    # Approval authority is stamped only by the human gate.
                    result = {key: value for key, value in result.items()
                              if key not in {"buyer_approved", "approval_generation"}}
                try:
                    self._validate_json_schema_value(result, agent.get("output_schema") or {}, f"{agent['agent_id']}.result")
                except ValueError as error:
                    writer(self._trace_event(
                        "agent_contract_rejected",
                        task.get("run_id", ""),
                        step_id=step["step_id"],
                        agent_id=agent["agent_id"],
                        direction="output",
                        error_message=str(error),
                        message=f"Rejected invalid output from {agent['name']}.",
                    ))
                    raise
                duration_ms = round((perf_counter() - started) * 1000, 1)
                reported_failure = self._contains_execution_failure(result)
                failure_details = {}
                if reported_failure:
                    failure = result if isinstance(result, dict) else {}
                    failure_details = {
                        'error_type': failure.get('error_type') or 'AgentReportedFailure',
                        'error_message': str(failure.get('error_message') or failure.get('reason') or 'The agent did not produce a usable result.')[:4000],
                        'requires_buyer_retry': bool(failure.get('requires_buyer_retry')),
                    }
                writer(self._trace_event(
                    "agent_failed" if reported_failure else "agent_completed",
                    task.get("run_id", ""),
                    step_id=step["step_id"],
                    agent_id=agent["agent_id"],
                    agent_name=agent["name"],
                    bound_tools=agent.get("tools", []),
                    attempt=attempt + 1,
                    step_generation=int(task.get('step_generation', 0) or 0),
                    **failure_details,
                    execution_wave=step.get("execution_wave"),
                    duration_ms=duration_ms,
                    fan_out_index=task.get("fan_out_index"),
                    parallel_group_id=task.get("parallel_group_id"),
                    parallel_group_size=task.get("parallel_group_size"),
                    parallel_index=task.get("parallel_index"),
                    parallel=bool(task.get("parallel", False)),
                    concurrency_limit=task.get("concurrency_limit"),
                    response=result,
                    message=(f"{agent['name']} could not produce a usable result; recovery is required."
                             if reported_failure else f"{agent['name']} completed in {duration_ms} ms."),
                ))
                event: dict[str, Any] = {
                    "step": step["step_id"],
                    "agent_id": agent["agent_id"],
                    "agent": agent["name"],
                    "status": "failed" if reported_failure else "completed",
                    "attempts": attempt + 1,
                    "step_generation": int(task.get('step_generation', 0) or 0),
                    **failure_details,
                }
                if step.get("for_each"):
                    index = task["fan_out_index"]
                    event["fan_out_index"] = index
                    generation = int(task.get("step_generation", 0) or 0)
                    return {
                        "worker_results": {f"{step['step_id']}::g{generation}::{index:08d}": result},
                        "selected_agents": [agent["agent_id"]],
                        "llm_usage": llm_usage,
                        "events": [event],
                    }
                return {
                    "outputs": {step["step_id"]: {"agent_id": agent["agent_id"], "result": result}},
                    "completed_steps": [step["step_id"]],
                    "completed_generations": {step["step_id"]: int(task.get("step_generation", 0) or 0)},
                    "selected_agents": [agent["agent_id"]],
                    "llm_usage": llm_usage,
                    "events": [event],
                }
            except Exception as error:
                last_error = error
                llm_usage.extend(self._record_agent_model_calls(task, getattr(error, "agent_model_calls", []), writer))
                duration_ms = round((perf_counter() - started) * 1000, 1)
                will_retry = (
                    attempt < self.max_retries
                    and agent.get("retry_safe") is True
                    and isinstance(error, (TimeoutError, ConnectionError))
                )
                writer(self._trace_event(
                    "agent_retrying" if will_retry else "agent_failed",
                    task.get("run_id", ""),
                    step_id=step["step_id"],
                    agent_id=agent["agent_id"],
                    agent_name=agent["name"],
                    attempt=attempt + 1,
                    step_generation=int(task.get("step_generation", 0) or 0),
                    duration_ms=duration_ms,
                    execution_wave=step.get("execution_wave"),
                    fan_out_index=task.get("fan_out_index"),
                    parallel_group_id=task.get("parallel_group_id"),
                    parallel_group_size=task.get("parallel_group_size"),
                    parallel_index=task.get("parallel_index"),
                    parallel=bool(task.get("parallel", False)),
                    concurrency_limit=task.get("concurrency_limit"),
                    error_type=type(error).__name__,
                    error_message=str(error)[:4000],
                    message=f"{agent['name']} failed ({type(error).__name__})." + (" Retrying." if will_retry else " Automatic retry is unavailable for this failure."),
                ))
                if will_retry:
                    continue
                break
        assert last_error is not None
        failure_fingerprint = sha256((type(last_error).__name__ + ":" + str(last_error)[:4000]).encode()).hexdigest()[:16]
        failed_result = {
            "__execution_status__": "failed",
            "agent_id": agent["agent_id"],
            "error_type": type(last_error).__name__,
            "failure_fingerprint": failure_fingerprint,
            "requires_buyer_retry": bool(getattr(last_error, "requires_buyer_retry", False)),
            "error_message": str(last_error)[:4000],
            "attempts": attempt + 1,
        }
        failed_event = {
            "step": step["step_id"],
            "agent_id": agent["agent_id"],
            "agent": agent["name"],
            "status": "failed",
            "step_generation": int(task.get("step_generation", 0) or 0),
            "attempts": attempt + 1,
            "error_type": type(last_error).__name__,
            "failure_fingerprint": failure_fingerprint,
            "requires_buyer_retry": bool(getattr(last_error, "requires_buyer_retry", False)),
        }
        if step.get("for_each"):
            index = task.get("fan_out_index", 0)
            generation = int(task.get("step_generation", 0) or 0)
            failed_event["fan_out_index"] = index
            return {
                "worker_results": {f"{step['step_id']}::g{generation}::{index:08d}": failed_result},
                "selected_agents": [agent["agent_id"]],
                "events": [failed_event],
                "llm_usage": llm_usage,
            }
        return {
            "outputs": {step["step_id"]: {"agent_id": agent["agent_id"], "result": failed_result}},
            "completed_steps": [step["step_id"]],
            "completed_generations": {step["step_id"]: int(task.get("step_generation", 0) or 0)},
            "selected_agents": [agent["agent_id"]],
            "events": [failed_event],
            "llm_usage": llm_usage,
        }

    def _join(self, state: GraphState) -> dict[str, Any]:
        outputs: dict[str, Any] = {}
        completed: list[str] = []
        graph_data = {
            "request": state.get("request", ""),
            "context": state.get("context", {}),
            "memory": state.get("conversation_memory", {"latest": None, "previous": []}),
            "outputs": state.get("outputs", {}),
        }
        completed_so_far = self._completed_step_ids(state)
        workers = state.get("worker_results", {})
        for step in self._active_plan(state):
            if not step.get("for_each") or step["step_id"] in completed_so_far:
                continue
            generation = int((state.get("step_generations", {}) or {}).get(step["step_id"], 0) or 0)
            prefix = f"{step['step_id']}::g{generation}::"
            # Read legacy generation-zero checkpoints written before worker keys
            # included a generation marker.
            indexed_results: dict[int, Any] = {}
            for key, value in sorted(workers.items()):
                if key.startswith(prefix):
                    index_text = key[len(prefix):]
                elif generation == 0 and key.startswith(f"{step['step_id']}::") and "::g" not in key:
                    index_text = key[len(f"{step['step_id']}::"):]
                else:
                    continue
                try:
                    item_index = int(index_text)
                except ValueError:
                    continue
                # Current generation keys sort after legacy keys and therefore
                # replace them if a checkpoint was resumed across this upgrade.
                indexed_results[item_index] = value
            results = [indexed_results[index] for index in sorted(indexed_results)]
            # The join node runs after every agent invocation, including steps
            # unrelated to a later fan-out. Resolve its source only after at least
            # one worker for that fan-out has returned; upstream outputs or gated
            # context may not exist yet.
            if not results:
                continue
            source_error: str | None = None
            try:
                source = self._resolve_reference(step["for_each"][5:], graph_data)
            except (KeyError, IndexError, TypeError, ValueError) as error:
                source = None
                source_error = str(error)
            if isinstance(source, list) and set(indexed_results) == set(range(len(source))):
                outputs[step["step_id"]] = {"agent_id": step["agent_id"], "result": results}
                completed.append(step["step_id"])
            else:
                # A changed/missing source or a partial worker set is an
                # unsuccessful step, not a reason to dispatch the same work a
                # second time. Preserve returned items as evidence for the
                # outcome reviewer, which can ask the buyer or replan safely.
                expected_count = len(source) if isinstance(source, list) else None
                message = (
                    source_error
                    or f"Expected {expected_count if expected_count is not None else 'a list of'} fan-out result(s), received {len(results)}."
                )
                outputs[step["step_id"]] = {
                    "agent_id": step["agent_id"],
                    "result": {
                        "__execution_status__": "failed",
                        "failure_stage": "fan_out_join",
                        "error_type": "FanOutJoinIncomplete",
                        "error_message": message[:4000],
                        "expected_items": expected_count,
                        "received_items": len(results),
                        "partial_results": results,
                    },
                }
                completed.append(step["step_id"])
        if not outputs:
            return {}
        generations = {
            step_id: int((state.get("step_generations", {}) or {}).get(step_id, 0) or 0)
            for step_id in completed
        }
        return {"outputs": outputs, "completed_steps": completed, "completed_generations": generations}

