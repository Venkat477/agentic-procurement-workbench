from __future__ import annotations

import sys
import os
from typing import Any, AsyncIterator

from procurement_poc.storage.agent_profiles import AgentProfileStore
from procurement_poc.storage.checkpoint import SQLiteCheckpointer
from procurement_poc.storage.model_config import ModelConfigStore
from procurement_poc.catalog.hub import build_agent_hub
from procurement_poc.storage.trace_store import WorkflowTraceStore


class ProcurementSupervisor:
    """Thin application boundary around the discovered agent catalog and LangGraph runner."""

    def __init__(self, checkpointer: SQLiteCheckpointer | None = None, max_retries: int = 1) -> None:
        self.checkpointer = checkpointer or SQLiteCheckpointer()
        checkpoint_path = self.checkpointer.path
        trace_path = checkpoint_path.with_name(
            f"{checkpoint_path.stem}.traces{checkpoint_path.suffix or '.sqlite3'}"
        )
        self.trace_store = WorkflowTraceStore(trace_path, legacy_database_path=checkpoint_path)
        self.hub = build_agent_hub()
        self.agent_profiles = AgentProfileStore(checkpoint_path)
        if hasattr(self.hub, "set_profile_store"):
            self.hub.set_profile_store(self.agent_profiles)
        self.model_config = ModelConfigStore(self.checkpointer.path)
        try:
            from procurement_poc.dynamic_graph import DynamicWorkflowGraph
            self.dynamic_graph = DynamicWorkflowGraph(
                self.hub,
                self.model_config,
                str(self.checkpointer.path),
                max_retries=max_retries,
            )
            self._graph_import_error: ImportError | None = None
        except ImportError as error:
            self.dynamic_graph = None
            self._graph_import_error = error

    async def handle(self, request: str, context: dict[str, Any] | None = None, run_id: str | None = None) -> dict[str, Any]:
        if self.dynamic_graph is None:
            raise self._dependency_error("run dynamic workflows")
        return await self.dynamic_graph.invoke(request, context or {}, run_id)

    async def handle_stream(
        self,
        request: str,
        context: dict[str, Any] | None = None,
        run_id: str | None = None,
        conversation_id: str | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        if self.dynamic_graph is None:
            raise self._dependency_error("stream dynamic workflows")
        memory = await self._conversation_memory(conversation_id or "")
        async for event in self.dynamic_graph.stream(
            request,
            context or {},
            run_id,
            conversation_memory=memory,
        ):
            yield event

    async def _conversation_memory(self, conversation_id: str) -> dict[str, Any]:
        approved_result_paths: dict[str, list[str]] = {}
        available_agents = await self.agent_catalog()
        approved_source_ids = {
            agent["agent_id"]
            for agent in available_agents
            if agent.get("planner_enabled") is True and agent.get("approval_after") is True
        }
        for agent in available_agents:
            if agent.get("planner_enabled") is not True:
                continue
            properties = (agent.get("input_schema") or {}).get("properties", {}) or {}
            for field_schema in properties.values():
                if not isinstance(field_schema, dict):
                    continue
                source_agent_id = field_schema.get("x-approved-agent-ref")
                if source_agent_id and str(source_agent_id) in approved_source_ids:
                    approved_result_paths.setdefault(str(source_agent_id), []).append(
                        str(field_schema.get("x-approved-result-path", ""))
                    )
        return self.trace_store.recent_conversation_memory(
            conversation_id,
            approved_result_paths=approved_result_paths,
        )

    async def _refresh_planner_retry_memory(
        self,
        run_id: str,
        decision: bool | dict[str, Any],
    ) -> bool | dict[str, Any]:
        if isinstance(decision, dict):
            # Reserved provenance can only be supplied by this server, including
            # for runs absent from trace history (for example non-streamed runs).
            decision = {key: value for key, value in decision.items() if not key.startswith("_trusted_")}
        if not isinstance(decision, dict) or decision.get("retry_planner") is not True:
            return decision
        conversation_id = self.trace_store.conversation_id_for_run(run_id)
        if not conversation_id:
            return decision
        refreshed_memory = await self._conversation_memory(conversation_id)
        # This reserved value is injected by the server, not trusted from the
        # browser payload. It refreshes stale checkpoint memory before replanning.
        return {**decision, "_trusted_conversation_memory": refreshed_memory}

    async def resume(self, run_id: str, decision: bool | dict[str, Any]) -> dict[str, Any]:
        if self.dynamic_graph is None:
            raise self._dependency_error("resume dynamic workflows")
        refreshed_decision = await self._refresh_planner_retry_memory(run_id, decision)
        return await self.dynamic_graph.resume(run_id, refreshed_decision)

    async def resume_stream(self, run_id: str, decision: bool | dict[str, Any]) -> AsyncIterator[dict[str, Any]]:
        if self.dynamic_graph is None:
            raise self._dependency_error("stream workflow resume")
        refreshed_decision = await self._refresh_planner_retry_memory(run_id, decision)
        async for event in self.dynamic_graph.stream_resume(run_id, refreshed_decision):
            yield event

    async def invoke_agent(self, agent_id: str, inputs: dict[str, Any]) -> Any:
        return await self.hub.invoke(agent_id, inputs)

    async def agent_catalog(self) -> list[dict[str, Any]]:
        catalog = await self.hub.catalog()
        configured_agent_ids = os.environ.get("AGENT_HUB_ALLOWED_AGENT_IDS")
        if configured_agent_ids is None:
            configured_agent_ids = os.environ.get("PROCUREMENT_ALLOWED_AGENT_IDS", "")
        configured_tool_ids = os.environ.get("AGENT_HUB_ALLOWED_TOOL_IDS")
        if configured_tool_ids is None:
            configured_tool_ids = os.environ.get("PROCUREMENT_ALLOWED_TOOL_IDS", "")
        allowed = {
            agent_id.strip()
            for agent_id in configured_agent_ids.split(",")
            if agent_id.strip()
        }
        allowed_tools = {
            tool_id.strip()
            for tool_id in configured_tool_ids.split(",")
            if tool_id.strip()
        }
        catalog = tuple(
            agent for agent in catalog
            if (not allowed or agent.agent_id in allowed)
            and (
                not allowed_tools
                or {
                    str(tool if isinstance(tool, str) else tool.get("name") or tool.get("tool_id"))
                    for tool in agent.tool_allowlist
                } <= allowed_tools
            )
        )
        return [
            {
                "agent_id": agent.agent_id,
                "name": agent.name,
                "description": agent.description,
                "tools": list(agent.tool_allowlist),
                "input_schema": agent.input_schema,
                "output_schema": agent.output_schema,
                "trust_zone": agent.trust_zone,
                "approval_after": agent.approval_after,
                "approval_after_condition": agent.approval_after_condition,
                "input_gate": agent.input_gate,
                "input_gate_schema": agent.input_gate_schema,
                "version": agent.version,
                "planner_guidance": agent.planner_guidance,
                "model_configuration": agent.model_configuration,
                "capability_status": agent.capability_status,
                "planner_enabled": agent.planner_enabled,
                "status_note": agent.status_note,
                "retry_safe": agent.retry_safe,
                "profile_customized": self.agent_profiles.get(agent.agent_id) is not None,
                "profile_editable": True,
            }
            for agent in catalog
        ]

    async def agent_catalog_summary(self) -> list[dict[str, Any]]:
        return [
            {
                "agent_id": agent["agent_id"],
                "name": agent["name"],
                "description": agent["description"],
                "capability_status": agent["capability_status"],
                "planner_enabled": agent["planner_enabled"],
            }
            for agent in await self.agent_catalog()
        ]

    async def agent_details(self, agent_id: str) -> dict[str, Any]:
        agent = next((item for item in await self.agent_catalog() if item["agent_id"] == agent_id), None)
        if agent is None:
            raise LookupError(f"Agent is not available in this workspace: {agent_id}")
        return agent

    async def save_agent_profile(self, agent_id: str, description: str, planner_guidance: str, reset: bool = False) -> dict[str, Any]:
        await self.agent_details(agent_id)
        if reset:
            self.agent_profiles.reset(agent_id)
        else:
            self.agent_profiles.save(agent_id, description, planner_guidance)
        return await self.agent_details(agent_id)

    async def test_model(self) -> str:
        if self.dynamic_graph is None:
            raise self._dependency_error("test model settings")
        return await self.dynamic_graph.test_model()

    def _dependency_error(self, action: str) -> RuntimeError:
        missing = str(self._graph_import_error or "LangGraph dependencies are unavailable")
        command = f"{sys.executable} -m pip install -e ."
        return RuntimeError(f"Cannot {action}: {missing}. Install dependencies into this server's Python with `{command}`.")

    def close(self) -> None:
        if self.dynamic_graph is not None:
            self.dynamic_graph.close()
