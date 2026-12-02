"""Planning pipeline: gather context, request, review, then publish the decision."""
from typing import Any
from collections.abc import Callable

from langgraph.config import get_stream_writer

from procurement_poc.workflow.contracts import GraphState, WorkflowPlan
from procurement_poc.workflow.planning.contracts import PlanDecision
from procurement_poc.workflow.planning.context import PlanningContextBuilder
from procurement_poc.workflow.planning.model import PlanningModel
from procurement_poc.workflow.planning.review import PlanningReview
from procurement_poc.workflow.planning.commit import PlanningCommit


class PlanningPipeline:
    """Run independent planning phases through explicit collaborators."""

    def __init__(self, *, context: PlanningContextBuilder, model: PlanningModel,
                 review: PlanningReview, commit: PlanningCommit,
                 model_factory: Callable[..., Any], trace_event: Callable[..., dict[str, Any]]) -> None:
        self.context = context
        self.model = model
        self.review = review
        self.commit = commit
        self.model_factory = model_factory
        self.trace_event = trace_event

    async def plan(self, state: GraphState) -> dict[str, Any]:
        writer = get_stream_writer()
        writer(self.trace_event("planning_started", state["run_id"], message="Matching the requirement to available agent capabilities."))
        planner_config = state.get("llm_config") or {}
        structured_output_options: dict[str, Any] = {"include_raw": True}
        if planner_config.get("provider") in {"openai", "azure_openai"}:
            structured_output_options.update(method="json_schema", strict=True)
        planner = self.model_factory(planner_config).with_structured_output(
            WorkflowPlan,
            **structured_output_options,
        )
        context = await self.context._build_planning_context(state, writer)
        draft = await self.model._request_planner_draft(state, context, planner, writer)
        decision = await self.review._review_planner_draft(state, context, draft, planner, writer)
        if not isinstance(decision, PlanDecision):
            return decision
        return self.commit._commit_planner_decision(state, context, decision, writer)
