"""Ephemeral phase results. Persisted graph state remains in contracts.py."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from procurement_poc.catalog.models import AgentSpec
from procurement_poc.workflow.contracts import WorkflowPlan


@dataclass
class PlanningContext:
    is_replan: bool
    discovered_by_id: dict[str, AgentSpec]
    agent_specs: tuple[AgentSpec, ...]
    catalog: list[dict[str, Any]]
    completion_requirements: list[dict[str, Any]]
    permitted_tool_ids: list[str]
    completed_ids: set[str]
    previous_plan: list[dict[str, Any]]
    completed_records: list[dict[str, Any]]
    planner_conversation_memory: dict[str, Any]
    payload: dict[str, Any]


@dataclass
class PlannerDraft:
    plan: WorkflowPlan
    structured: dict[str, Any]
    schema_validation_error: ValueError | None
    usage_records: list[dict[str, Any]]


@dataclass
class PlanDecision:
    plan: WorkflowPlan
    goal_statement: str
    completion_criteria: list[str]
    usage_records: list[dict[str, Any]]
    validated_steps: list[dict[str, Any]]
    revisited_step_ids: set[str]
