"""Streaming responsibilities for the workflow runner."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from time import perf_counter
from typing import Any, AsyncIterator

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.types import Command

from procurement_poc.runtime_identity import exclusive_run


class WorkflowStreaming:
    async def invoke(self, request: str, context: dict[str, Any] | None = None, run_id: str | None = None) -> dict[str, Any]:
        run_id = run_id or str(uuid.uuid4())
        initial = self._initial_state(request, context, run_id)
        with exclusive_run(self.checkpoint_path, run_id):
            async with AsyncSqliteSaver.from_conn_string(self.checkpoint_path) as checkpointer:
                app = self._build(checkpointer)
                config = self._run_config(run_id)
                if (await app.aget_state(config)).values:
                    raise ValueError("This run ID already exists; resume it or start a new run.")
                result = await app.ainvoke(initial, config=config)
            return self._response(result, run_id)

    async def stream(
        self,
        request: str,
        context: dict[str, Any] | None = None,
        run_id: str | None = None,
        conversation_memory: dict[str, Any] | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        run_id = run_id or str(uuid.uuid4())
        started = perf_counter()
        initial = self._initial_state(request, context, run_id, conversation_memory)
        async for event in self._stream_graph(initial, run_id):
            if event.get("kind") == "workflow_result":
                result = event["data"]
                duration_ms = round((perf_counter() - started) * 1000, 1)
                lifecycle_event = "workflow_stopped" if result.get("status") == "cancelled" else "workflow_paused" if result.get("approval_required") else "workflow_completed"
                yield self._trace_event(
                    lifecycle_event,
                    run_id,
                    status=result.get("status"),
                    duration_ms=duration_ms,
                    message=(
                        f"Workflow stopped ({result.get('status')}) after {duration_ms} ms."
                        if result.get("status") == "cancelled"
                        else f"Workflow paused for buyer action ({result.get('status')}) after {duration_ms} ms."
                        if result.get("approval_required")
                        else f"Workflow ended with status {result.get('status')} in {duration_ms} ms."
                    ),
                )
            yield event

    async def stream_resume(self, run_id: str, decision: bool | dict[str, Any]) -> AsyncIterator[dict[str, Any]]:
        resume_value = decision if isinstance(decision, dict) else {"approved": bool(decision)}
        started = perf_counter()
        retry_failed_task = resume_value.get("retry_failed_task") is True
        graph_input = None if retry_failed_task else Command(resume=resume_value)
        async for event in self._stream_graph(graph_input, run_id, retry_failed_task=retry_failed_task):
            if event.get("kind") == "workflow_result":
                result = event["data"]
                duration_ms = round((perf_counter() - started) * 1000, 1)
                lifecycle_event = "workflow_stopped" if result.get("status") == "cancelled" else "workflow_paused" if result.get("approval_required") else "workflow_completed"
                yield self._trace_event(
                    lifecycle_event,
                    run_id,
                    status=result.get("status"),
                    duration_ms=duration_ms,
                    message=(
                        f"Workflow stopped ({result.get('status')}) after {duration_ms} ms."
                        if result.get("status") == "cancelled"
                        else f"Workflow paused again for buyer action ({result.get('status')}) after {duration_ms} ms."
                        if result.get("approval_required")
                        else f"Resumed workflow ended with status {result.get('status')} in {duration_ms} ms."
                    ),
                )
            yield event

    @classmethod
    def _failed_node_names(cls, snapshot: Any) -> list[str]:
        failed_tasks = [
            task for task in getattr(snapshot, "tasks", ())
            if getattr(task, "error", None)
        ]
        return sorted({str(task.name) for task in failed_tasks if getattr(task, "name", None)})

    @classmethod
    def _ensure_retryable_failed_task(cls, snapshot: Any) -> list[str]:
        failed_nodes = cls._failed_node_names(snapshot)
        if not failed_nodes:
            raise ValueError("This workflow has no failed graph task to retry.")
        unsafe_nodes = set(failed_nodes) - cls.RETRYABLE_FAILED_NODES
        if unsafe_nodes:
            raise ValueError(
                "The failed workflow includes a node that may have side effects and cannot be retried automatically: "
                + ", ".join(sorted(unsafe_nodes))
            )
        return failed_nodes

    async def _stream_graph(
        self,
        graph_input: Any,
        run_id: str,
        *,
        retry_failed_task: bool = False,
    ) -> AsyncIterator[dict[str, Any]]:
        config = self._run_config(run_id)
        with exclusive_run(self.checkpoint_path, run_id):
            async with AsyncSqliteSaver.from_conn_string(self.checkpoint_path) as checkpointer:
                app = self._build(checkpointer)
                snapshot = await app.aget_state(config)
                if isinstance(graph_input, dict) and snapshot.values:
                    raise ValueError("This run ID already exists; resume its saved checkpoint or start a new run.")
                if isinstance(graph_input, Command):
                    self._validate_resume_checkpoint(snapshot, graph_input.resume)
                if retry_failed_task:
                    snapshot = await app.aget_state(config)
                    failed_nodes = self._ensure_retryable_failed_task(snapshot)
                    yield self._trace_event(
                        "failed_node_retry_started",
                        run_id,
                        failed_nodes=failed_nodes,
                        message=(
                            f"Retrying {', '.join(failed_nodes)} from its saved checkpoint; "
                            "completed agent outputs and buyer inputs are unchanged."
                        ),
                    )
                    graph_input = None
                if isinstance(graph_input, dict):
                    yield self._trace_event("workflow_started", run_id,
                        request={"requirement": graph_input["request"], "context": graph_input.get("context", {})},
                        message="Request accepted; loading the available agent catalog.")
                else:
                    yield self._trace_event("workflow_resumed", run_id,
                        message="Retrying a failed model node from its checkpoint." if retry_failed_task
                        else "Resuming the saved workflow checkpoint.")
                try:
                    async for part in app.astream(
                        graph_input,
                        config=config,
                        stream_mode=["updates", "custom"],
                        version="v2",
                    ):
                        if part["type"] == "updates":
                            for node_name, update in part["data"].items():
                                # Empty state updates are represented as None in LangGraph's
                                # update stream. A non-fan-out join intentionally returns {}.
                                if node_name == "join" and isinstance(update, dict) and update.get("completed_steps"):
                                    step_ids = update["completed_steps"]
                                    yield self._trace_event(
                                        "fanout_joined",
                                        run_id,
                                        step_ids=step_ids,
                                        message=f"Parallel work joined for {', '.join(step_ids)}.",
                                    )
                            continue
                        if part["type"] != "custom":
                            continue
                        event = part["data"]
                        yield {
                            **event,
                            "run_id": run_id,
                            "timestamp": event.get("timestamp") or datetime.now(timezone.utc).isoformat(),
                        }
                except Exception as error:
                    try:
                        failed_snapshot = await app.aget_state(config)
                        failed_nodes = self._failed_node_names(failed_snapshot)
                        retryable_nodes = [node for node in failed_nodes if node in self.RETRYABLE_FAILED_NODES]
                        yield self._trace_event(
                            "workflow_node_failed",
                            run_id,
                            failed_nodes=failed_nodes,
                            retryable_nodes=retryable_nodes if len(retryable_nodes) == len(failed_nodes) else [],
                            error_type=type(error).__name__,
                            message=(
                                f"Workflow node {', '.join(failed_nodes)} failed. "
                                "Retry is available from Trace History when the failed node is safe to repeat."
                                if failed_nodes else f"Workflow execution failed ({type(error).__name__})."
                            ),
                        )
                    except Exception:
                        pass
                    raise

                snapshot = await app.aget_state(config)
                state = dict(snapshot.values)
                interrupts = [
                    interrupt_item
                    for task in getattr(snapshot, "tasks", ())
                    for interrupt_item in (getattr(task, "interrupts", ()) or ())
                ]
                if interrupts:
                    state["__interrupt__"] = interrupts
                usage_records = [call.get("usage", {}) for call in state.get("llm_usage", [])]
                if usage_records:
                    def total_or_none(field: str) -> int | float | None:
                        values = [record.get(field) for record in usage_records]
                        if not values or any(value is None for value in values):
                            return None
                        return sum(values)

                    by_model: dict[tuple[str, str], list[dict[str, Any]]] = {}
                    for call in state.get("llm_usage", []):
                        key = (str(call.get("provider", "unknown")), str(call.get("model", "unknown")))
                        by_model.setdefault(key, []).append(call)

                    def model_total(calls: list[dict[str, Any]], field: str) -> int | float | None:
                        values = [call.get("usage", {}).get(field) for call in calls]
                        if not values or any(value is None for value in values):
                            return None
                        return sum(values)

                    per_model = []
                    for (provider, model_name), calls in sorted(by_model.items()):
                        per_model.append({
                            "provider": provider,
                            "model": model_name,
                            "model_calls": len(calls),
                            "cumulative_latency_ms": round(sum(float(call["duration_ms"]) for call in calls), 1)
                            if all(call.get("duration_ms") is not None for call in calls) else None,
                            "input_tokens": model_total(calls, "input_tokens"),
                            "output_tokens": model_total(calls, "output_tokens"),
                            "total_tokens": model_total(calls, "total_tokens"),
                            "estimated_cost_usd": round(sum(float(call["usage"]["estimated_cost_usd"]) for call in calls), 8)
                            if all(call.get("usage", {}).get("estimated_cost_usd") is not None for call in calls) else None,
                        })
                    yield self._trace_event(
                        "workflow_usage_summary",
                        run_id,
                        usage={
                            "model_calls": len(usage_records),
                            "input_tokens": total_or_none("input_tokens"),
                            "output_tokens": total_or_none("output_tokens"),
                            "total_tokens": total_or_none("total_tokens"),
                            "input_cost_usd": round(sum(float(record["input_cost_usd"]) for record in usage_records), 8)
                            if all(record.get("input_cost_usd") is not None for record in usage_records) else None,
                            "output_cost_usd": round(sum(float(record["output_cost_usd"]) for record in usage_records), 8)
                            if all(record.get("output_cost_usd") is not None for record in usage_records) else None,
                            "estimated_cost_usd": round(sum(float(record["estimated_cost_usd"]) for record in usage_records), 8)
                            if all(record.get("estimated_cost_usd") is not None for record in usage_records) else None,
                            "by_model": per_model,
                            "cost_basis": "sum of per-call estimates using configured rates",
                        },
                        message="LLM token and estimated cost totals for this workflow.",
                    )
                yield {"kind": "workflow_result", "data": self._response(state, run_id)}

    async def resume(self, run_id: str, decision: bool | dict[str, Any]) -> dict[str, Any]:
        resume_value = decision if isinstance(decision, dict) else {"approved": bool(decision)}
        with exclusive_run(self.checkpoint_path, run_id):
            async with AsyncSqliteSaver.from_conn_string(self.checkpoint_path) as checkpointer:
                app = self._build(checkpointer)
                config = self._run_config(run_id)
                if resume_value.get("retry_failed_task") is True:
                    self._ensure_retryable_failed_task(await app.aget_state(config))
                    result = await app.ainvoke(None, config=config)
                else:
                    self._validate_resume_checkpoint(await app.aget_state(config), resume_value)
                    result = await app.ainvoke(Command(resume=resume_value), config=config)
            return self._response(result, run_id)

    @staticmethod
    def _validate_resume_checkpoint(snapshot: Any, decision: Any) -> None:
        pending = [item for task in getattr(snapshot, "tasks", ())
                   for item in (getattr(task, "interrupts", ()) or ())]
        if not pending:
            raise ValueError("This workflow has no pending buyer decision. Refresh Trace History for its current status.")
        expected = decision.get("expected_interrupt_id") if isinstance(decision, dict) else None
        if expected is not None and expected not in {item.id for item in pending}:
            raise ValueError("This decision is out of date. Reopen the current review from Trace History.")

