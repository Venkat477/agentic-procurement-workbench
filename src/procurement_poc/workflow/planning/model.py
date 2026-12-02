"""Initial structured planner call and its observable model response."""
from __future__ import annotations

import json
import uuid
from time import perf_counter
from typing import Any

from procurement_poc.workflow.contracts import WorkflowPlan, GraphState
from procurement_poc.workflow.planning.contracts import PlannerDraft, PlanningContext


from .ports import ModelPorts


class PlanningModel:
    def __init__(self, ports: ModelPorts) -> None:
        self.ports = ports

    async def _request_planner_draft(self, state: GraphState, context: PlanningContext, planner, writer) -> PlannerDraft:
        payload = context.payload
        model_config = state.get("llm_config", {})
        model_name = model_config.get("model", "configured model")
        provider = model_config.get("provider", "unknown")
        system_prompt = self.ports.planner_instructions()
        user_prompt = json.dumps(payload, ensure_ascii=False, default=str, separators=(",", ":"))
        planner_messages = [("system", system_prompt), ("human", user_prompt)]
        call_id = str(uuid.uuid4())
        llm_started = perf_counter()
        writer(self.ports.trace_event(
            "planner_llm_started",
            state["run_id"],
            call_id=call_id,
            provider=provider,
            model=model_name,
            request={"requirement": state["request"], "context": state.get("context", {})},
            prompt=[{"role": role, "content": content} for role, content in planner_messages],
            message=f"Asking {provider}/{model_name} to select agents and order their work.",
        ))
        structured: dict[str, Any] | None = None
        schema_validation_error: ValueError | None = None
        try:
            structured = await planner.ainvoke(planner_messages)
            if not isinstance(structured, dict):
                raise ValueError(
                    f"Planner {provider}/{model_name} returned no structured result "
                    f"(received {type(structured).__name__})."
                )
            try:
                if structured.get("parsing_error"):
                    raise ValueError(str(structured["parsing_error"]))
                plan = structured.get("parsed")
                if not isinstance(plan, WorkflowPlan):
                    plan = WorkflowPlan.model_validate(plan)
            except (ValueError, TypeError) as error:
                schema_validation_error = ValueError(str(error))
                # This placeholder is never executable. It routes malformed
                # structured output through the same single repair as bad refs.
                plan = WorkflowPlan(plan_summary="Draft needs contract repair",
                    goal_statement=state.get("goal_statement") or state["request"],
                    completion_criteria=state.get("completion_criteria") or [],
                    clarification_question=None, revisit_step_ids=[], steps=[])
        except Exception as error:
            failed_raw = structured.get("raw") if isinstance(structured, dict) else None
            failed_duration_ms = round((perf_counter() - llm_started) * 1000, 1)
            failed_usage = self.ports.usage_with_cost(failed_raw, model_config)
            writer(self.ports.trace_event(
                "planner_llm_failed",
                state["run_id"],
                call_id=call_id,
                provider=provider,
                model=model_name,
                duration_ms=failed_duration_ms,
                response=self.ports.raw_message_details(failed_raw),
                usage=failed_usage,
                error_type=type(error).__name__,
                error_message=str(error)[:4000],
                message=f"Planner model request failed ({type(error).__name__}).",
            ))
            raise
        llm_duration_ms = round((perf_counter() - llm_started) * 1000, 1)
        raw_response = structured.get("raw")
        usage = self.ports.usage_with_cost(raw_response, model_config)
        writer(self.ports.trace_event(
            "planner_llm_completed",
            state["run_id"],
            call_id=call_id,
            provider=provider,
            model=model_name,
            duration_ms=llm_duration_ms,
            response=self.ports.raw_message_details(raw_response),
            parsed_response=plan.model_dump(mode="json"),
            usage=usage,
            message=f"Planner model returned a decision in {llm_duration_ms} ms.",
        ))
        usage_records = [{"call_id": call_id, "provider": provider, "model": model_name, "duration_ms": llm_duration_ms, "usage": usage}]
        return PlannerDraft(plan, structured, schema_validation_error, usage_records)
