"""Scripted planner/Hub doubles and an isolated persistent graph harness."""
from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from procurement_poc.dynamic_graph import DynamicWorkflowGraph, FinalResponse, OutcomeAssessment, PlannedInput, PlannedStep, WorkflowPlan
from procurement_poc.model_config import ModelConfigStore
from procurement_poc.models import AgentSpec


class _StructuredDouble:
    def __init__(self, owner: "_ModelDouble", schema: type[Any]) -> None:
        self.owner = owner
        self.schema = schema

    async def ainvoke(self, messages: Any) -> dict[str, Any]:
        self.owner.calls.append((self.schema, messages))
        if self.schema is WorkflowPlan:
            plan = self.owner.plans.pop(0)
            raw_text = plan.model_dump_json()
        elif self.schema is OutcomeAssessment:
            assessment = self.owner.assessments.pop(0)
            raw_text = assessment.model_dump_json()
            plan = assessment
        elif self.schema is FinalResponse:
            plan = FinalResponse(answer="The deterministic workflow completed from registered evidence.")
            raw_text = plan.model_dump_json()
        else:  # pragma: no cover - guards future model-call additions
            raise AssertionError(f"Unexpected structured model schema: {self.schema}")
        raw = SimpleNamespace(
            content=raw_text,
            tool_calls=[],
            response_metadata={"model_name": "deterministic-test-model"},
            usage_metadata={"input_tokens": 17, "output_tokens": 9, "total_tokens": 26},
        )
        return {"parsed": plan, "raw": raw, "parsing_error": None}

class _ModelDouble:
    def __init__(
        self,
        plans: list[WorkflowPlan],
        assessments: list[OutcomeAssessment] | None = None,
    ) -> None:
        self.plans = list(plans)
        self.assessments = list(assessments or [])
        self.calls: list[tuple[type[Any], Any]] = []

    def with_structured_output(self, schema: type[Any], **_: Any) -> _StructuredDouble:
        return _StructuredDouble(self, schema)

class _HubDouble:
    def __init__(
        self,
        agents: list[AgentSpec],
        *,
        barrier_count: int = 0,
        slow_item: str = "",
        responses: dict[str, dict[str, Any]] | None = None,
    ) -> None:
        self.agents = tuple(agents)
        self.invocations: list[tuple[str, dict[str, Any]]] = []
        self.responses = responses or {}
        self.active = 0
        self.max_active = 0
        self.barrier_count = barrier_count
        self.slow_item = slow_item
        self.all_started = asyncio.Event()
        self.release_slow = asyncio.Event()

    async def catalog(self) -> tuple[AgentSpec, ...]:
        return self.agents

    async def invoke_versioned(
        self, agent_id: str, inputs: dict[str, Any], version: str, tool_contract_version: str
    ) -> dict[str, Any]:
        self.invocations.append((agent_id, dict(inputs)))
        self.active += 1
        self.max_active = max(self.max_active, self.active)
        try:
            if self.barrier_count:
                if len(self.invocations) >= self.barrier_count:
                    self.all_started.set()
                await self.all_started.wait()
                if inputs.get("item") == self.slow_item:
                    await self.release_slow.wait()
            return dict(self.responses.get(agent_id, {"value": inputs.get("item", "done")}))
        finally:
            self.active -= 1

class _Harness(DynamicWorkflowGraph):
    def __init__(self, hub: _HubDouble, model: _ModelDouble, directory: str) -> None:
        self.model_double = model
        config_store = ModelConfigStore(Path(directory) / "model-config.sqlite")
        super().__init__(hub, config_store, str(Path(directory) / "checkpoints.sqlite"))

    def _get_base_model(self, config_snapshot: dict[str, Any] | None = None) -> _ModelDouble:
        return self.model_double

def _step(
    step_id: str,
    agent_id: str = "worker",
    *,
    depends_on: list[str] | None = None,
    for_each: str | None = None,
    inputs: list[PlannedInput] | None = None,
) -> PlannedStep:
    return PlannedStep(
        step_id=step_id,
        agent_id=agent_id,
        depends_on=depends_on or [],
        inputs=inputs or [],
        for_each=for_each,
        rationale=f"Run registered capability {agent_id} for {step_id}.",
        success_criteria=["The agent returns a schema-valid result."],
    )

def _plan(*steps: PlannedStep) -> WorkflowPlan:
    return WorkflowPlan(
        plan_summary="Run only the required registered capabilities.",
        goal_statement="Complete the buyer request with registered evidence.",
        completion_criteria=["The requested evidence is returned."],
        clarification_question=None,
        revisit_step_ids=[],
        steps=list(steps),
    )

def _agent(
    *,
    agent_id: str = "worker",
    input_schema: dict[str, Any] | None = None,
    output_schema: dict[str, Any] | None = None,
    approval_after: bool = False,
    approval_after_condition: dict[str, Any] | None = None,
) -> AgentSpec:
    return AgentSpec(
        agent_id=agent_id,
        name=f"{agent_id.title()} Agent",
        tool_allowlist=(),
        description="A deterministic test capability.",
        input_schema=input_schema or {"type": "object", "properties": {}},
        output_schema=output_schema or {
            "type": "object",
            "properties": {"value": {"type": "string"}},
            "required": ["value"],
            "additionalProperties": False,
        },
        approval_after=approval_after,
        approval_after_condition=approval_after_condition or {},
        version="test-agent-v1",
    )

def _result(events: list[dict[str, Any]]) -> dict[str, Any]:
    results = [event["data"] for event in events if event.get("kind") == "workflow_result"]
    if not results:
        raise AssertionError("The workflow emitted no result")
    return results[-1]

def _trace_names(events: list[dict[str, Any]]) -> list[str]:
    return [event.get("event", "") for event in events if event.get("kind") == "trace_event"]
