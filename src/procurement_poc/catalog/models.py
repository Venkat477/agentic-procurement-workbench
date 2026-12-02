from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class AgentSpec:
    agent_id: str
    name: str
    tool_allowlist: tuple[Any, ...]
    description: str
    input_schema: dict[str, Any] = field(default_factory=dict)
    output_schema: dict[str, Any] = field(default_factory=dict)
    trust_zone: str = "default"
    approval_after: bool = False
    approval_after_condition: dict[str, Any] = field(default_factory=dict)
    input_gate: str | None = None
    input_gate_schema: dict[str, Any] = field(default_factory=dict)
    version: str = ""
    planner_guidance: str = ""
    model_configuration: dict[str, Any] = field(default_factory=dict)
    capability_status: str = "available"
    planner_enabled: bool = True
    status_note: str = ""
    retry_safe: bool = False


@dataclass(frozen=True)
class AgentRegistration:
    spec: AgentSpec
    runtime: Any

