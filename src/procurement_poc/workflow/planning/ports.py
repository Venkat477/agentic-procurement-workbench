"""Explicit collaborators used by each planning phase.

The graph wires its existing policies into these callables at each planning
invocation. Phases do not inherit the graph or discover helpers through its MRO.
These objects are invocation-local and never enter checkpointed graph state.
"""
from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from procurement_poc.catalog.models import AgentSpec
from procurement_poc.workflow.contracts import GraphState

Record = dict[str, Any]
TraceEvent = Callable[..., Record]


@dataclass(frozen=True)
class ContextPorts:
    catalog: Callable[[], Awaitable[tuple[AgentSpec, ...]]]
    active_plan: Callable[[GraphState], list[Record]]
    agent_record: Callable[[AgentSpec], Record]
    completed_step_ids: Callable[[GraphState], set[str]]
    context_outline: Callable[..., Any]
    model_outputs: Callable[[GraphState], Record]
    planner_confirmed_context: Callable[..., Record]
    recovered_confirmed_gate_steps: Callable[..., list[Record]]
    request_completion_requirements: Callable[..., list[Record]]
    trace_event: TraceEvent


@dataclass(frozen=True)
class ModelPorts:
    planner_instructions: Callable[[], str]
    raw_message_details: Callable[..., Record | None]
    trace_event: TraceEvent
    usage_with_cost: Callable[..., Record]


@dataclass(frozen=True)
class ReviewPorts(ModelPorts):
    clarification_resolved_by_gate: Callable[..., bool]
    completion_capability_gap: Callable[..., str | None]
    completion_criteria_with_requirements: Callable[..., list[str]]
    confirmation_gate_step_ids: Callable[..., list[str]]
    confirmed_gate_context_keys: Callable[..., set[str]]
    confirmed_gate_records: Callable[..., Record]
    validate_completion_coverage: Callable[..., None]
    validate_plan: Callable[..., list[Record]]


@dataclass(frozen=True)
class CommitPorts:
    agent_record: Callable[[AgentSpec], Record]
    execution_waves: Callable[..., list[Record]]
    max_concurrency: Callable[[], int]
    plan_projection: Callable[[Record], Record]
    trace_event: TraceEvent
