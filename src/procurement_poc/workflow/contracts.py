"""Typed planning decisions and persisted LangGraph state contracts."""
from __future__ import annotations

import operator
from typing import Annotated, Any, Literal, TypedDict

from pydantic import BaseModel, ConfigDict, Field


class PlannedInput(BaseModel):
    """One typed assignment from a plan step to a registered agent input."""

    model_config = ConfigDict(extra="forbid", strict=True)

    name: str = Field(min_length=1, description="Exact input field name from the selected agent's input schema")
    source: Literal["reference", "fan_out_item", "literal"] = Field(
        description="Where this input value comes from; use references for request, context, memory, or step results."
    )
    reference: str | None = Field(
        description="Bare reference path without a $ref: prefix; required only when source is reference."
    )
    literal_value: str | int | float | bool | None = Field(
        description="A scalar copied explicitly from buyer-provided data; Boolean values must instead use a registered reference."
    )
    def validate_binding_shape(self) -> "PlannedInput":
        if self.source == "reference":
            if not self.reference or self.reference.startswith("$ref:") or self.literal_value is not None:
                raise ValueError("reference bindings require only a bare reference path")
        elif self.source == "fan_out_item":
            if self.reference is not None or self.literal_value is not None:
                raise ValueError("fan_out_item bindings cannot include a reference or literal value")
        elif self.source == "literal":
            if self.reference is not None or self.literal_value is None:
                raise ValueError("literal bindings require only a non-null scalar value")
        return self


class PlannedStep(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    step_id: str = Field(pattern=r"^[a-z][a-z0-9_]{0,63}$", description="Unique short identifier for this workflow step")
    agent_id: str = Field(min_length=1, description="An agent_id from the available agent catalog")
    depends_on: list[str] = Field(description="Step IDs whose results this step needs; use an empty list when independent")
    inputs: list[PlannedInput] = Field(
        description="Typed assignments for the selected agent's inputs. Use one entry per input field."
    )
    for_each: str | None = Field(description="Optional $ref path to a context array or prior-step result array whose entries should each run as a parallel task")
    rationale: str = Field(min_length=1, description="Why this agent and step are needed")
    success_criteria: list[str] = Field(
        description="Observable checks the outcome reviewer should use to decide whether this step result fulfills its planned purpose",
    )


class WorkflowPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    plan_summary: str = Field(min_length=1, description="Short explanation of the workflow this requirement needs")
    goal_statement: str = Field(min_length=1, description="The buyer's end goal, expressed without adding unstated requirements")
    completion_criteria: list[str] = Field(description="Observable conditions that must be true before the end goal can be marked complete")
    clarification_question: str | None = Field(
        description="Ask one question only when no selected registered input gate can collect the missing information; if supplied, return no executable steps.",
    )
    revisit_step_ids: list[str] = Field(
        description="On a replan, completed step IDs whose saved outputs no longer satisfy an explicitly updated goal or new evidence requirement. Include those same IDs in steps so they can be rerun; do not mark a step for revisit merely to repeat work.",
    )
    steps: list[PlannedStep] = Field(description="Executable steps; must be empty when asking a clarification question")

    def validate_decision_shape(self) -> "WorkflowPlan":
        question = (self.clarification_question or "").strip()
        if question:
            if self.steps:
                raise ValueError("A clarification response cannot contain executable steps")
            if self.revisit_step_ids:
                raise ValueError("A clarification response cannot request completed-step revisits")
        elif not self.steps:
            raise ValueError("A plan without steps must provide one clarification question")
        if not self.goal_statement.strip() or not self.plan_summary.strip():
            raise ValueError("Plan summary and goal statement must not be blank")
        if any(not item.strip() for item in self.completion_criteria):
            raise ValueError("Completion criteria cannot contain blank entries")
        if not question and not self.completion_criteria:
            raise ValueError("An executable workflow must include observable completion criteria")
        if len(self.revisit_step_ids) != len(set(self.revisit_step_ids)):
            raise ValueError("revisit_step_ids cannot contain duplicates")
        return self


class OutcomeAssessment(BaseModel):
    decision: Literal["continue", "complete", "replan", "ask_user"] = Field(
        description="Whether to continue the approved pending plan, the buyer's goal is fulfilled, more registered-agent work is needed, or the buyer must provide direction"
    )
    reason: str = Field(description="Evidence-based explanation for the decision")
    question: str | None = Field(default=None, description="One concise question for the buyer when decision is ask_user")
    input_gate_step_id: str | None = Field(
        default=None,
        description="Exact pending approved step ID whose registered input gate can collect this decision, or null if none. Choose continue when that step is dependency-ready; its agent must run before its form can be shown.",
    )
    step_ids_to_revisit: list[str] = Field(
        default_factory=list,
        description="Existing workflow step IDs whose work is incomplete or invalidated and must be reconsidered during replanning",
    )


class FinalResponse(BaseModel):
    answer: str = Field(description="Grounded final answer for the buyer")


class MissingPlanInputError(ValueError):
    """Raised when a planner placeholder violates an agent's declared input contract."""


class GraphState(TypedDict, total=False):
    run_id: str
    request: str
    context: dict[str, Any]
    conversation_memory: dict[str, Any]
    llm_config: dict[str, Any]
    policy_version: str
    workspace_allowed_agent_ids: list[str]
    workspace_allowed_tool_ids: list[str]
    catalog_snapshot: list[dict[str, Any]]
    run_manifest: dict[str, Any]
    plan: list[dict[str, Any]]
    approved_plan: list[dict[str, Any]]
    plan_summary: str
    goal_statement: str
    completion_criteria: list[str]
    completion_requirements: list[dict[str, Any]]
    execution_waves: list[dict[str, Any]]
    outputs: Annotated[dict[str, Any], operator.or_]
    worker_results: Annotated[dict[str, Any], operator.or_]
    completed_steps: Annotated[list[str], operator.add]
    step_generations: Annotated[dict[str, int], operator.or_]
    completed_generations: Annotated[dict[str, int], operator.or_]
    approval_generations: Annotated[dict[str, int], operator.or_]
    confirmed_gate_inputs: Annotated[dict[str, dict[str, Any]], operator.or_]
    events: Annotated[list[dict[str, Any]], operator.add]
    selected_agents: Annotated[list[str], operator.add]
    approvals: Annotated[dict[str, bool], operator.or_]
    workflow_control_acknowledgements: Annotated[dict[str, int], operator.or_]
    llm_usage: Annotated[list[dict[str, Any]], operator.add]
    plan_approved: bool
    replan_requested: bool
    replan_reason: str
    replan_review_required: bool
    replan_step_ids: list[str]
    replan_count: int
    replans_since_checkpoint: int
    clarification_origin: str
    clarification_replan_pending: bool
    planner_context_retry_count: int
    clarification_history: Annotated[list[dict[str, str]], operator.add]
    outcome_decision: str
    outcome_assessment: dict[str, Any]
    workflow_resolution: str
    status: str
    clarification_question: str
    pending_input_revision: str
    input_revision_review_required: bool
    input_revision_count: int
    final_answer: str


class WorkerState(TypedDict, total=False):
    llm_config: dict[str, Any]
    clarification_history: list[dict[str, str]]
    request: str
    context: dict[str, Any]
    outputs: dict[str, Any]
    step: dict[str, Any]
    inputs: dict[str, Any]
    fan_out_index: int
    fan_out_item: Any
    dispatch_error: dict[str, Any]
    parallel_group_id: str
    parallel_group_size: int
    step_generation: int
    parallel_index: int
    parallel: bool
    concurrency_limit: int
    workspace_allowed_agent_ids: list[str]
    workspace_allowed_tool_ids: list[str]
    tool_contract_version: str

