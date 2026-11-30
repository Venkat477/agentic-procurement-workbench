"""Planning pipeline: gather context, request, review, then publish the decision."""
from typing import Any

from langgraph.config import get_stream_writer

from .contracts import GraphState, WorkflowPlan
from .planning_types import PlanDecision
from .planning_context import PlanningContextBuilder
from .planning_model import PlanningModel
from .planning_review import PlanningReview
from .planning_commit import PlanningCommit
from .prompts import planner_instructions


class WorkflowPlanning(PlanningContextBuilder, PlanningModel, PlanningReview, PlanningCommit):
    _planner_instructions = staticmethod(planner_instructions)

    async def _plan(self, state: GraphState) -> dict[str, Any]:
        writer = get_stream_writer()
        writer(self._trace_event("planning_started", state["run_id"], message="Matching the requirement to available agent capabilities."))
        planner_config = state.get("llm_config") or {}
        structured_output_options: dict[str, Any] = {"include_raw": True}
        if planner_config.get("provider") in {"openai", "azure_openai"}:
            structured_output_options.update(method="json_schema", strict=True)
        planner = self._get_base_model(planner_config).with_structured_output(
            WorkflowPlan,
            **structured_output_options,
        )
        context = await self._build_planning_context(state, writer)
        draft = await self._request_planner_draft(state, context, planner, writer)
        decision = await self._review_planner_draft(state, context, draft, planner, writer)
        if not isinstance(decision, PlanDecision):
            return decision
        return self._commit_planner_decision(state, context, decision, writer)
