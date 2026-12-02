"""Agent Hub discovery, profile application and versioned invocation transports."""
from __future__ import annotations

import inspect
import asyncio
import hashlib
import json
import os
from dataclasses import replace
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urljoin
from urllib.request import Request, urlopen

from procurement_poc.catalog.models import AgentSpec
from procurement_poc.catalog.models import AgentRegistration
from procurement_poc.catalog.contracts import LOCAL_TOOL_CONTRACTS


class AgentHub:
    """Agent Hub contract: catalog discovery plus agent-id based invocation."""

    def __init__(self, registrations: list[AgentRegistration]) -> None:
        self.profile_store: Any | None = None
        bound: dict[str, AgentRegistration] = {}
        for registration in registrations:
            spec = registration.spec
            fixed_tool_records = []
            for tool in spec.tool_allowlist:
                tool_id = tool if isinstance(tool, str) else tool.get("name", tool.get("tool_id")) if isinstance(tool, dict) else None
                contract = LOCAL_TOOL_CONTRACTS.get(str(tool_id))
                if contract is None:
                    raise ValueError(f"Local agent {spec.agent_id} declares unregistered tool {tool_id!r}")
                if spec.agent_id not in contract["granted_agent_ids"]:
                    raise PermissionError(f"Local agent {spec.agent_id} is not granted tool {tool_id}")
                fixed_tool_records.append({"name": tool_id, **contract})
            bound_spec = replace(
                spec,
                tool_allowlist=tuple(fixed_tool_records),
                version=spec.version or "local-demo-agent-v1",
            )
            bound[bound_spec.agent_id] = AgentRegistration(bound_spec, registration.runtime)
        self._registrations = bound

    async def catalog(self) -> tuple[AgentSpec, ...]:
        return self._apply_profiles(tuple(registration.spec for registration in self._registrations.values()))

    def set_profile_store(self, profile_store: Any) -> None:
        self.profile_store = profile_store

    def _apply_profiles(self, specs: tuple[AgentSpec, ...]) -> tuple[AgentSpec, ...]:
        if self.profile_store is None:
            return specs
        customized = []
        for spec in specs:
            profile = self.profile_store.get(spec.agent_id)
            if profile:
                spec = replace(
                    spec,
                    description=str(profile.get("description", spec.description)),
                    planner_guidance=str(profile.get("planner_guidance", spec.planner_guidance)),
                )
            customized.append(spec)
        return tuple(customized)

    def get(self, agent_id: str) -> AgentSpec:
        try:
            return self._registrations[agent_id].spec
        except KeyError as error:
            raise LookupError(f"Agent is not registered in this hub: {agent_id}") from error

    async def invoke(self, agent_id: str, inputs: dict[str, Any]) -> Any:
        try:
            runtime = self._registrations[agent_id].runtime
        except KeyError as error:
            raise LookupError(f"Agent is not registered in this hub: {agent_id}") from error
        runner = runtime.run
        if inspect.iscoroutinefunction(runner):
            return await runner(inputs)
        # Keep blocking local agent handlers from pinning the event loop and
        # serializing otherwise independent LangGraph Send tasks.
        result = await asyncio.to_thread(runner, inputs)
        return await result if inspect.isawaitable(result) else result

    async def invoke_versioned(self, agent_id: str, inputs: dict[str, Any], version: str, tool_contract_version: str) -> Any:
        spec = self.get(agent_id)
        if version and spec.version != version:
            raise RuntimeError(f"Pinned agent version {version} is unavailable for {agent_id}; catalog has {spec.version}")
        current_tool_version = hashlib.sha256(
            json.dumps(list(spec.tool_allowlist), sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str).encode()
        ).hexdigest()[:16]
        if tool_contract_version and current_tool_version != tool_contract_version:
            raise RuntimeError(f"Pinned tool contract {tool_contract_version} is unavailable for {agent_id}; catalog has {current_tool_version}")
        return await self.invoke(agent_id, inputs)


class RemoteAgentHub:
    """HTTP adapter for a hub exposing GET /agents and POST /agents/{id}/invoke."""

    def __init__(self, base_url: str, bearer_token: str = "") -> None:
        self.base_url = base_url.rstrip("/") + "/"
        self.bearer_token = bearer_token
        self.profile_store: Any | None = None

    def set_profile_store(self, profile_store: Any) -> None:
        self.profile_store = profile_store

    async def catalog(self) -> tuple[AgentSpec, ...]:
        payload = await asyncio.to_thread(self._request, "GET", "agents", None)
        records = payload.get("agents", payload) if isinstance(payload, dict) else payload
        if not isinstance(records, list):
            raise ValueError("Agent Hub catalog response must contain an agents array")
        for index, record in enumerate(records):
            if not isinstance(record, dict):
                raise ValueError(f"Agent Hub catalog entry {index} must be an object")
        specs = tuple(self._parse_spec(record) for record in records)
        if self.profile_store is None:
            return specs
        customized = []
        for spec in specs:
            profile = self.profile_store.get(spec.agent_id)
            if profile:
                spec = replace(
                    spec,
                    description=str(profile.get("description", spec.description)),
                    planner_guidance=str(profile.get("planner_guidance", spec.planner_guidance)),
                )
            customized.append(spec)
        return tuple(customized)

    async def invoke(self, agent_id: str, inputs: dict[str, Any]) -> Any:
        return await self._request_async("POST", f"agents/{quote(agent_id, safe='')}/invoke", inputs)

    async def invoke_versioned(self, agent_id: str, inputs: dict[str, Any], version: str, tool_contract_version: str) -> Any:
        headers = {
            "X-Agent-Version": version,
            "X-Tool-Contract-Version": tool_contract_version,
        }
        response = await self._request_async("POST", f"agents/{quote(agent_id, safe='')}/invoke", inputs, headers)
        if not isinstance(response, dict):
            raise RuntimeError(f"Versioned Agent Hub response for {agent_id} must be an object")
        if response.get("__agent_version__") != version:
            raise RuntimeError(f"Agent Hub did not honor pinned version {version} for {agent_id}")
        if response.get("__tool_contract_version__") != tool_contract_version:
            raise RuntimeError(f"Agent Hub did not honor the pinned tool contract for {agent_id}")
        if "__agent_result__" not in response:
            raise RuntimeError(f"Versioned Agent Hub response for {agent_id} is missing __agent_result__")
        envelope = {"__agent_result__": response["__agent_result__"]}
        if "__agent_observability__" in response:
            envelope["__agent_observability__"] = response["__agent_observability__"]
        return envelope

    async def _request_async(self, method: str, path: str, body: dict[str, Any] | None, extra_headers: dict[str, str] | None = None) -> Any:
        return await asyncio.to_thread(self._request, method, path, body, extra_headers)

    def _request(self, method: str, path: str, body: dict[str, Any] | None, extra_headers: dict[str, str] | None = None) -> Any:
        headers = {"Accept": "application/json"}
        headers.update(extra_headers or {})
        if self.bearer_token:
            headers["Authorization"] = f"Bearer {self.bearer_token}"
        data = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(body).encode("utf-8")
        request = Request(urljoin(self.base_url, path), data=data, headers=headers, method=method)
        try:
            with urlopen(request, timeout=60) as response:
                return json.loads(response.read())
        except HTTPError as error:
            if error.code == 429 or error.code >= 500:
                raise ConnectionError(f"Transient Agent Hub response: HTTP {error.code}") from error
            raise RuntimeError(f"Agent Hub request failed: {error}") from error
        except (URLError, TimeoutError) as error:
            raise ConnectionError(f"Agent Hub connection failed: {error}") from error

    @staticmethod
    def _parse_spec(record: dict[str, Any]) -> AgentSpec:
        for schema_name in ("input_schema", "output_schema"):
            if not isinstance(record.get(schema_name), dict):
                raise ValueError(f"Agent Hub catalog entry {record.get('agent_id', '<unknown>')} must publish {schema_name}")
        if not str(record.get("version", "")).strip():
            raise ValueError(f"Agent Hub catalog entry {record.get('agent_id', '<unknown>')} must publish a version")
        capability_status = str(record.get("capability_status", "available"))
        if capability_status not in {"available", "conditional", "prototype"}:
            raise ValueError(f"Agent Hub catalog entry {record.get('agent_id', '<unknown>')} has unsupported capability_status {capability_status!r}")
        planner_enabled = record.get("planner_enabled", True)
        if not isinstance(planner_enabled, bool):
            raise ValueError(f"Agent Hub catalog entry {record.get('agent_id', '<unknown>')} planner_enabled must be a boolean")
        if not isinstance(record.get("retry_safe", False), bool):
            raise ValueError("Agent Hub retry_safe must be a boolean")
        if capability_status == "prototype" and planner_enabled:
            raise ValueError(f"Agent Hub catalog prototype {record.get('agent_id', '<unknown>')} must set planner_enabled to false")
        tools = record.get("tools", record.get("tool_allowlist", [])) or []
        if isinstance(tools, str):
            tools = [tools]
        if isinstance(tools, dict):
            tools = [{"name": name, **(details if isinstance(details, dict) else {})} for name, details in tools.items()]
        if not isinstance(tools, (list, tuple)):
            raise ValueError(f"Agent Hub catalog entry {record.get('agent_id', '<unknown>')} tools must be an array or object")
        tool_records = []
        for tool in tools:
            if not isinstance(tool, dict):
                raise ValueError(f"Agent Hub tool entries must publish a fixed schema and grant; invalid tool on {record.get('agent_id', '<unknown>')}")
            tool_id = str(tool.get("name") or tool.get("tool_id") or "").strip()
            if not tool_id or not isinstance(tool.get("input_schema"), dict) or not isinstance(tool.get("output_schema"), dict):
                raise ValueError(f"Agent Hub tool on {record.get('agent_id', '<unknown>')} needs a name and fixed input_schema/output_schema")
            if not tool.get("grant") and not tool.get("grants"):
                raise ValueError(f"Agent Hub tool {tool_id} must publish its authorization grant")
            tool_records.append({**tool, "name": tool_id})
        return AgentSpec(
            agent_id=str(record["agent_id"]),
            name=str(record["name"]),
            description=str(record.get("description", "")),
            tool_allowlist=tuple(tool_records),
            input_schema=record.get("input_schema", {}),
            output_schema=record.get("output_schema", {}),
            trust_zone=str(record.get("trust_zone", "default")),
            approval_after=bool(record.get("approval_after", False)),
            approval_after_condition=record.get("approval_after_condition", {}) if isinstance(record.get("approval_after_condition", {}), dict) else {},
            input_gate=str(record["input_gate"]) if record.get("input_gate") else None,
            input_gate_schema=record.get("input_gate_schema", {}) or {},
            version=str(record.get("version", "")),
            planner_guidance=str(record.get("planner_guidance", record.get("system_instructions", ""))),
            model_configuration=record.get("model_configuration", {}) if isinstance(record.get("model_configuration", {}), dict) else {},
            capability_status=capability_status,
            planner_enabled=planner_enabled,
            status_note=str(record.get("status_note", "")),
            retry_safe=record.get("retry_safe", False),
        )


def build_agent_hub() -> AgentHub | RemoteAgentHub:
    endpoint = os.environ.get("AGENT_HUB_URL", "").strip()
    if endpoint:
        return RemoteAgentHub(endpoint, os.environ.get("AGENT_HUB_TOKEN", ""))
    return build_demo_hub()


def build_demo_hub() -> AgentHub:
    from procurement_poc.catalog.local import local_registrations
    return AgentHub(local_registrations())
