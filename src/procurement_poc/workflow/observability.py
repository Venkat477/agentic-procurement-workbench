"""Observability responsibilities for the workflow runner."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
import uuid

from procurement_poc.runtime_identity import BUILD_ID


class WorkflowObservability:
    @staticmethod
    def _trace_event(event: str, run_id: str, **details: Any) -> dict[str, Any]:
        usage = details.get("usage") if isinstance(details.get("usage"), dict) else {}
        is_model_event = bool(details.get("provider") or details.get("model"))
        latency_ms = details.get("latency_ms", details.get("duration_ms"))
        input_tokens = details.get("input_tokens", usage.get("input_tokens"))
        output_tokens = details.get("output_tokens", usage.get("output_tokens"))
        estimated_cost = details.get("estimated_cost_usd", usage.get("estimated_cost_usd"))
        if latency_ms is not None:
            latency_status = "measured"
        elif event.endswith("_started"):
            latency_status = "pending"
        elif is_model_event:
            latency_status = "unavailable"
        else:
            latency_status = "not_applicable"
        if event == "workflow_usage_summary":
            metrics_status = "aggregate"
        elif is_model_event and event.endswith("_started"):
            metrics_status = "pending"
        elif is_model_event and input_tokens is None and output_tokens is None:
            metrics_status = "usage_unavailable"
        elif is_model_event and estimated_cost is None:
            metrics_status = "cost_unavailable" if event in {"agent_model_completed", "agent_model_failed"} else "cost_rate_unconfigured"
        elif is_model_event:
            metrics_status = "available"
        else:
            metrics_status = "not_applicable"
        return {
            "kind": "trace_event",
            "build_id": BUILD_ID,
            "event": event,
            "run_id": run_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "latency_ms": latency_ms,
            "latency_status": latency_status,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "estimated_cost_usd": estimated_cost,
            "metrics_status": metrics_status,
            "model_call_id": details.get("call_id") if is_model_event else None,
            **details,
        }

    @staticmethod
    def _raw_message_details(message: Any) -> dict[str, Any] | None:
        if message is None:
            return None
        metadata = getattr(message, "response_metadata", {}) or {}
        return {
            "content": getattr(message, "content", None),
            "tool_calls": getattr(message, "tool_calls", None),
            "model": metadata.get("model_name", metadata.get("model")),
            "finish_reason": metadata.get("finish_reason", metadata.get("stop_reason")),
        }

    @staticmethod
    def _usage_with_cost(message: Any, config: dict[str, Any] | None) -> dict[str, Any]:
        response_metadata = getattr(message, "response_metadata", {}) or {}
        usage = getattr(message, "usage_metadata", None) or response_metadata.get("token_usage") or response_metadata.get("usage") or {}
        input_details = usage.get("input_token_details") or usage.get("prompt_tokens_details") or {}
        cached_input = input_details.get("cache_read", input_details.get("cached_tokens", input_details.get("cache_read_input_tokens")))

        def token_count(*keys: str) -> int | None:
            for key in keys:
                value = usage.get(key)
                if value is not None:
                    try:
                        return int(value)
                    except (TypeError, ValueError):
                        return None
            return None

        input_tokens = token_count("input_tokens", "prompt_tokens", "prompt_token_count")
        output_tokens = token_count("output_tokens", "completion_tokens", "candidates_token_count")
        total_tokens = token_count("total_tokens", "total_token_count")
        if total_tokens is None and input_tokens is not None and output_tokens is not None:
            total_tokens = input_tokens + output_tokens
        try:
            cached_input_tokens = int(cached_input) if cached_input is not None else 0
        except (TypeError, ValueError):
            cached_input_tokens = 0

        settings = config or {}
        input_rate = settings.get("input_cost_per_1m_tokens")
        output_rate = settings.get("output_cost_per_1m_tokens")
        cached_rate = settings.get("cached_input_cost_per_1m_tokens")
        estimated_cost = None
        input_cost = None
        output_cost = None
        if input_tokens is not None and output_tokens is not None and input_rate is not None and output_rate is not None:
            billable_input = max(0, input_tokens - cached_input_tokens)
            input_cost = billable_input * float(input_rate) / 1_000_000
            input_cost += cached_input_tokens * float(cached_rate if cached_rate is not None else input_rate) / 1_000_000
            output_cost = output_tokens * float(output_rate) / 1_000_000
            estimated_cost = input_cost + output_cost
        return {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": total_tokens,
            "cached_input_tokens": cached_input_tokens,
            "input_cost_per_1m_tokens_usd": input_rate,
            "output_cost_per_1m_tokens_usd": output_rate,
            "cached_input_cost_per_1m_tokens_usd": cached_rate,
            "input_cost_usd": round(input_cost, 8) if input_cost is not None else None,
            "output_cost_usd": round(output_cost, 8) if output_cost is not None else None,
            "estimated_cost_usd": round(estimated_cost, 8) if estimated_cost is not None else None,
            "cost_basis": "configured token rates; estimate",
            "cached_rate_fallback_to_input_rate": bool(cached_input_tokens and cached_rate is None),
        }

    @staticmethod
    def _unwrap_agent_observability(result: Any) -> tuple[Any, list[dict[str, Any]]]:
        """Unwrap the optional Agent Hub response envelope carrying model-level spans."""
        if not isinstance(result, dict) or "__agent_result__" not in result:
            return result, []
        if "__agent_observability__" not in result:
            return result["__agent_result__"], []
        envelope = result.get("__agent_observability__")
        calls = envelope.get("model_calls", []) if isinstance(envelope, dict) else None
        if not isinstance(calls, list):
            raise ValueError("Agent Hub __agent_observability__.model_calls must be an array")
        return result["__agent_result__"], [call for call in calls if isinstance(call, dict)]


    def _record_agent_model_calls(self, task, model_calls, writer):
        step = task["step"]
        agent = step["agent"]
        llm_usage = []
        for model_call in model_calls:
            usage = dict(model_call.get("usage")) if isinstance(model_call.get("usage"), dict) else {}
            for field in ("input_tokens", "output_tokens", "total_tokens", "cached_input_tokens"):
                if usage.get(field) is not None:
                    try:
                        usage[field] = int(usage[field])
                    except (TypeError, ValueError):
                        usage[field] = None
            for field in ("input_cost_usd", "output_cost_usd", "estimated_cost_usd"):
                if usage.get(field) is not None:
                    try:
                        usage[field] = float(usage[field])
                    except (TypeError, ValueError):
                        usage[field] = None
            if usage.get("total_tokens") is None and usage.get("input_tokens") is not None and usage.get("output_tokens") is not None:
                try:
                    usage["total_tokens"] = int(usage["input_tokens"]) + int(usage["output_tokens"])
                except (TypeError, ValueError):
                    usage["total_tokens"] = None
            call_id = str(model_call.get("call_id") or uuid.uuid4())
            provider = str(model_call.get("provider") or "unknown")
            model_name = str(model_call.get("model") or "unknown")
            duration = model_call.get("duration_ms", model_call.get("latency_ms"))
            writer(self._trace_event(
                "agent_model_failed" if model_call.get("status") == "failed" else "agent_model_completed",
                task.get("run_id", ""),
                call_id=call_id,
                provider=provider,
                model=model_name,
                agent_id=agent["agent_id"],
                agent_name=agent["name"],
                step_id=step["step_id"],
                step_generation=int(task.get("step_generation", 0) or 0),
                execution_wave=step.get("execution_wave"),
                parallel_group_id=task.get("parallel_group_id"),
                parallel_group_size=task.get("parallel_group_size"),
                parallel_index=task.get("parallel_index"),
                parallel=bool(task.get("parallel", False)),
                concurrency_limit=task.get("concurrency_limit"),
                duration_ms=duration,
                request=model_call.get("request"),
                prompt=model_call.get("prompt"),
                response=model_call.get("response"),
                parsed_response=model_call.get("parsed_response"),
                stage=model_call.get("stage"),
                error_type=model_call.get("error_type"),
                error_message=model_call.get("error_message"),
                validation_error=model_call.get("validation_error"),
                usage=usage,
                message=f"Agent model call {model_call.get('status', 'completed')}: {provider}/{model_name}.",
            ))
            llm_usage.append({
                "call_id": call_id,
                "provider": provider,
                "model": model_name,
                "duration_ms": duration,
                "usage": usage,
            })
        return llm_usage
