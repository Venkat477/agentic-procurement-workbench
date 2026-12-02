"""Public workflow runner: graph topology, state, routing and planning wiring."""
from __future__ import annotations

import os
from dataclasses import asdict
from typing import Any

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.graph import END, START, StateGraph

from procurement_poc.storage.model_config import ModelConfigStore
from procurement_poc.integrations.model_runtime import configured_model
from procurement_poc.catalog.hub import AgentHub, RemoteAgentHub
from procurement_poc.workflow.validation import WorkflowValidation
from procurement_poc.workflow.evidence import WorkflowEvidence
from procurement_poc.workflow.human.revision import WorkflowRevision
from procurement_poc.workflow.presentation import WorkflowPresentation
from procurement_poc.workflow.completion import WorkflowCompletion
from procurement_poc.runtime_identity import BUILD_ID
from procurement_poc.workflow.contracts import (
    PlannedInput,
    PlannedStep,
    WorkflowPlan,
    OutcomeAssessment,
    FinalResponse,
    MissingPlanInputError,
    GraphState,
)
from procurement_poc.workflow.observability import WorkflowObservability
from procurement_poc.workflow.streaming import WorkflowStreaming
from procurement_poc.workflow.human.gate_context import WorkflowGateContext
from procurement_poc.workflow.human.approvals import WorkflowApprovals
from procurement_poc.workflow.outcomes import WorkflowOutcomes
from procurement_poc.workflow.human.clarification import WorkflowClarification
from procurement_poc.workflow.execution.state import WorkflowState
from procurement_poc.workflow.execution.dispatch import WorkflowDispatch
from procurement_poc.workflow.execution.worker import WorkflowWorker

from procurement_poc.workflow.planning import PlanningPipeline
from procurement_poc.workflow.prompts import planner_instructions
from procurement_poc.workflow.planning.context import PlanningContextBuilder
from procurement_poc.workflow.planning.model import PlanningModel
from procurement_poc.workflow.planning.review import PlanningReview
from procurement_poc.workflow.planning.commit import PlanningCommit
from procurement_poc.workflow.planning.ports import ContextPorts, ModelPorts, ReviewPorts, CommitPorts


class DynamicWorkflowGraph(
    WorkflowValidation,
    WorkflowEvidence,
    WorkflowRevision,
    WorkflowPresentation,
    WorkflowCompletion,
    WorkflowObservability,
    WorkflowStreaming,
    WorkflowGateContext,
    WorkflowApprovals,
    WorkflowOutcomes,
    WorkflowClarification,
    WorkflowState,
    WorkflowDispatch,
    WorkflowWorker
):
    """Compose focused lifecycle components without changing checkpoint node identities."""

    RETRYABLE_FAILED_NODES = {"plan", "outcome_review", "finalize"}

    def __init__(
        self,
        hub: AgentHub | RemoteAgentHub,
        model_config: ModelConfigStore,
        checkpoint_path: str,
        max_retries: int = 1,
    ) -> None:
        self.hub = hub
        self.model_config = model_config
        self.max_retries = max_retries
        self.checkpoint_path = checkpoint_path
        os.environ.setdefault("LANGGRAPH_STRICT_MSGPACK", "true")

    def close(self) -> None:
        # Checkpoint connections are scoped to invoke()/resume() and closed there.
        pass

    _planner_instructions = staticmethod(planner_instructions)

    async def _plan(self, state: GraphState) -> dict[str, Any]:
        # Wire current policies per invocation, preserving subclass overrides and
        # keeping collaborators out of checkpoint state and graph node identities.
        pipeline = PlanningPipeline(
            context=PlanningContextBuilder(ContextPorts(
                active_plan=self._active_plan,
                agent_record=self._agent_record,
                completed_step_ids=self._completed_step_ids,
                context_outline=self._context_outline,
                model_outputs=self._model_outputs,
                planner_confirmed_context=self._planner_confirmed_context,
                recovered_confirmed_gate_steps=self._recovered_confirmed_gate_steps,
                request_completion_requirements=self._request_completion_requirements,
                trace_event=self._trace_event,
                catalog=self.hub.catalog,
            )),
            model=PlanningModel(ModelPorts(
                planner_instructions=self._planner_instructions,
                raw_message_details=self._raw_message_details,
                trace_event=self._trace_event,
                usage_with_cost=self._usage_with_cost,
            )),
            review=PlanningReview(ReviewPorts(
                clarification_resolved_by_gate=self._clarification_resolved_by_gate,
                completion_capability_gap=self._completion_capability_gap,
                completion_criteria_with_requirements=self._completion_criteria_with_requirements,
                confirmation_gate_step_ids=self._confirmation_gate_step_ids,
                confirmed_gate_context_keys=self._confirmed_gate_context_keys,
                confirmed_gate_records=self._confirmed_gate_records,
                planner_instructions=self._planner_instructions,
                raw_message_details=self._raw_message_details,
                trace_event=self._trace_event,
                usage_with_cost=self._usage_with_cost,
                validate_completion_coverage=self._validate_completion_coverage,
                validate_plan=self._validate_plan,
            )),
            commit=PlanningCommit(CommitPorts(
                agent_record=self._agent_record,
                execution_waves=self._execution_waves,
                max_concurrency=self._max_concurrency,
                plan_projection=self._plan_projection,
                trace_event=self._trace_event,
            )),
            model_factory=self._get_base_model,
            trace_event=self._trace_event,
        )
        return await pipeline.plan(state)

    def _initial_state(
        self,
        request: str,
        context: dict[str, Any] | None,
        run_id: str,
        conversation_memory: dict[str, Any] | None = None,
    ) -> GraphState:
        return {
            "run_id": run_id,
            "request": request,
            "run_manifest": {"origin_build_id": BUILD_ID},
            "context": dict(context or {}),
            "conversation_memory": dict(conversation_memory or {"latest": None, "previous": []}),
            "plan": [],
            "approved_plan": [],
            "llm_config": asdict(self.model_config.load()),
            "policy_version": os.environ.get("WORKFLOW_POLICY_VERSION") or os.environ.get("PROCUREMENT_POLICY_VERSION", "local-demo-policy-v1"),
            "outputs": {},
            "worker_results": {},
            "completed_steps": [],
            "step_generations": {},
            "completed_generations": {},
            "approval_generations": {},
            "confirmed_gate_inputs": {},
            "pending_input_revision": "",
            "input_revision_review_required": False,
            "input_revision_count": 0,
            "events": [],
            "selected_agents": [],
            "approvals": {},
            "workflow_control_acknowledgements": {},
            "llm_usage": [],
            "plan_approved": False,
            "replan_requested": False,
            "replan_reason": "",
            "replan_review_required": False,
            "replan_step_ids": [],
            "replan_count": 0,
            "replans_since_checkpoint": 0,
            "clarification_origin": "",
            "clarification_replan_pending": False,
            "planner_context_retry_count": 0,
            "clarification_history": [],
            "outcome_decision": "",
            "outcome_assessment": {},
            "workflow_resolution": "",
            "execution_waves": [],
            "status": "planning",
        }

    @classmethod
    def _run_config(cls, run_id: str) -> dict[str, Any]:
        return {
            "configurable": {"thread_id": run_id},
            "run_name": "agentic_hub_workflow",
            "tags": ["agentic-hub-poc"],
            "metadata": {"thread_id": run_id, "session_id": run_id},
            "max_concurrency": cls._max_concurrency(),
            "recursion_limit": 1000,
        }

    async def test_model(self) -> str:
        model = self._get_base_model(asdict(self.model_config.load()))
        response = await model.ainvoke("Reply with the single word OK.")
        return str(getattr(response, "content", response))

    def _get_base_model(self, config_snapshot: dict[str, Any] | None = None) -> Any:
        snapshot = config_snapshot or asdict(self.model_config.load())
        return configured_model(snapshot, max_retries=self.max_retries, credentials=self.model_config.credentials)

    def _build(self, checkpointer: AsyncSqliteSaver) -> Any:
        graph = StateGraph(GraphState)
        graph.add_node("plan", self._plan)
        graph.add_node("plan_review", self._plan_review)
        graph.add_node("approval_gate", self._approval_gate)
        graph.add_node("dispatch", self._noop)
        graph.add_node("execute_agent", self._execute_agent)
        graph.add_node("join", self._join)
        graph.add_node("post_wave_gate", self._approval_gate)
        graph.add_node("outcome_review", self._outcome_review)
        graph.add_node("prepare_replan", self._prepare_replan)
        graph.add_node("replan_budget_gate", self._replan_budget_gate)
        graph.add_node("clarification_gate", self._clarification_gate)
        graph.add_node("revise_input", self._revise_input)
        graph.add_node("finalize", self._finalize)
        graph.add_edge(START, "plan")
        graph.add_conditional_edges("plan", self._after_plan, {"plan_review": "plan_review", "approval_gate": "approval_gate", "clarification_gate": "clarification_gate", "revise_input": "revise_input", "finalize": "finalize"})
        graph.add_conditional_edges("plan_review", self._after_plan_review, {"approval_gate": "approval_gate", "finalize": "finalize"})
        graph.add_conditional_edges("approval_gate", self._after_approval, {"replan": "plan", "dispatch": "dispatch", "finalize": "finalize"})
        graph.add_conditional_edges("dispatch", self._schedule, ["execute_agent", "outcome_review", "finalize"])
        graph.add_edge("execute_agent", "join")
        graph.add_edge("join", "post_wave_gate")
        graph.add_conditional_edges("post_wave_gate", self._after_post_wave_gate, {
            "post_wave_gate": "post_wave_gate",
            "outcome_review": "outcome_review",
            "plan": "plan",
            "finalize": "finalize",
        })
        graph.add_conditional_edges("outcome_review", self._after_outcome_review, {
            "continue": "approval_gate",
            "finalize": "finalize",
            "prepare_replan": "prepare_replan",
            "replan_budget_gate": "replan_budget_gate",
            "clarification_gate": "clarification_gate",
        })
        graph.add_edge("prepare_replan", "plan")
        graph.add_conditional_edges("replan_budget_gate", self._after_replan_budget, {
            "prepare_replan": "prepare_replan",
            "finalize": "finalize",
        })
        graph.add_conditional_edges("clarification_gate", self._after_clarification, {
            "plan": "plan",
            "prepare_replan": "prepare_replan",
            "revise_input": "revise_input",
            "finalize": "finalize",
        })
        graph.add_conditional_edges("revise_input", self._after_input_revision, {
            "prepare_replan": "prepare_replan",
            "clarification_gate": "clarification_gate",
            "finalize": "finalize",
        })
        graph.add_edge("finalize", END)
        return graph.compile(checkpointer=checkpointer)

    @staticmethod
    def _after_plan(state: GraphState) -> str:
        if state.get("pending_input_revision"):
            return "revise_input"
        if state.get("status") == "needs_clarification":
            return "clarification_gate"
        if state.get("status") != "planned":
            return "finalize"
        if state.get("plan_approved") and not state.get("replan_review_required"):
            return "approval_gate"
        return "plan_review"

    @staticmethod
    def _after_input_revision(state: GraphState) -> str:
        if state.get("status") == "cancelled":
            return "finalize"
        return "clarification_gate" if state.get("status") == "needs_clarification" else "prepare_replan"

    @staticmethod
    def _after_plan_review(state: GraphState) -> str:
        return "approval_gate" if state.get("plan_approved") else "finalize"

    @classmethod
    def _after_outcome_review(cls, state: GraphState) -> str:
        decision = state.get("outcome_decision")
        if decision == "continue":
            return "continue"
        if decision == "complete":
            return "finalize"
        if decision == "ask_user":
            return "clarification_gate"
        checkpoint_every = cls._replans_per_checkpoint()
        if int(state.get("replans_since_checkpoint", 0) or 0) >= checkpoint_every:
            return "replan_budget_gate"
        return "prepare_replan"

    @classmethod
    def _after_post_wave_gate(cls, state: GraphState) -> str:
        if state.get("status") == "cancelled":
            return "finalize"
        if cls._has_pending_human_gate(state):
            return "post_wave_gate"
        if state.get("replan_requested"):
            return "plan"
        return "outcome_review"

    @staticmethod
    def _after_replan_budget(state: GraphState) -> str:
        return "finalize" if state.get("status") == "cancelled" else "prepare_replan"

    @staticmethod
    def _after_clarification(state: GraphState) -> str:
        if state.get("status") == "cancelled":
            return "finalize"
        if state.get("pending_input_revision"):
            return "revise_input"
        return "prepare_replan" if state.get("clarification_replan_pending") else "plan"

    @staticmethod
    def _after_approval(state: GraphState) -> str:
        if state.get("status") == "cancelled":
            return "finalize"
        return "replan" if state.get("replan_requested") else "dispatch"

    @staticmethod
    def _noop(_: GraphState) -> dict[str, Any]:
        return {}

