"""Local JSON/SSE routes, static assets and request boundary validation."""
from __future__ import annotations

import asyncio
import json
import logging
import re
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse
from procurement_poc.storage.model_config import ModelConfigStore, PROVIDERS
from procurement_poc.integrations.web_search import WebSearch
from procurement_poc.storage.credentials import CredentialConfigurationError
from procurement_poc.supervisor import ProcurementSupervisor
from procurement_poc.runtime_identity import BUILD_ID
from pathlib import Path
from procurement_poc.server.runtime import AsyncLoopRuntime

WEB_ROOT = Path(__file__).resolve().parents[3] / "web"


def _resume_decision(payload: dict[str, Any]) -> bool | dict[str, Any]:
    if "decision" in payload:
        decision = payload["decision"]
        if isinstance(decision, bool):
            return decision
        if not isinstance(decision, dict):
            raise ValueError("decision must be a boolean or an object")
        if decision.get("retry_failed_task") is True:
            return {"retry_failed_task": True}
        if not isinstance(decision.get("approved"), bool):
            raise ValueError("decision.approved must be a boolean")
        return decision
    approved = payload.get("approved")
    if not isinstance(approved, bool):
        raise ValueError("approved must be a boolean")
    return approved

def handler_for(
    supervisor: ProcurementSupervisor,
    async_runtime: AsyncLoopRuntime | None = None,
) -> type[BaseHTTPRequestHandler]:
    runtime = async_runtime or AsyncLoopRuntime()

    class ProcurementHandler(BaseHTTPRequestHandler):
        def _json(self, status: int, payload: dict[str, Any]) -> None:
            body = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _payload(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 2_000_000:
                raise ValueError("Request body must be between 1 byte and 2 MB")
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict):
                raise ValueError("Request body must be a JSON object")
            return payload

        def _stream(self, events: Any, conversation_id: str | None = None) -> None:
            client_connected = True
            try:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache, no-transform")
                self.send_header("Connection", "close")
                self.send_header("X-Accel-Buffering", "no")
                self.end_headers()
            except ConnectionError:
                client_connected = False

            def send_frame(frame: str) -> None:
                self.wfile.write(frame.encode("utf-8"))
                self.wfile.flush()

            async def forward() -> None:
                nonlocal client_connected
                active_run_id = ""
                try:
                    async for payload in events:
                        try:
                            payload = await asyncio.to_thread(
                                supervisor.trace_store.record_event,
                                payload,
                                conversation_id,
                            )
                        except Exception:
                            logging.exception("Could not persist a workflow trace event")
                        active_run_id = str(payload.get("run_id") or active_run_id)
                        result_data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
                        active_run_id = str(result_data.get("run_id") or active_run_id)
                        kind = payload.get("kind")
                        event_name = "result" if kind == "workflow_result" else "trace"
                        body = json.dumps(payload, ensure_ascii=False, default=str)
                        if client_connected:
                            try:
                                await asyncio.to_thread(send_frame, f"event: {event_name}\ndata: {body}\n\n")
                            except ConnectionError:
                                # Leaving the page detaches the observer, not the approved
                                # workflow. Drain through its next gate/result so History
                                # receives the current checkpoint outcome and failures.
                                client_connected = False
                except Exception as error:
                    logging.exception("Streamed procurement workflow failed")
                    if active_run_id:
                        try:
                            await asyncio.to_thread(
                                supervisor.trace_store.record_event,
                                {
                                    "kind": "trace_event",
                                    "event": "request_failed",
                                    "run_id": active_run_id,
                                    "timestamp": datetime.now(timezone.utc).isoformat(),
                                    "error_type": type(error).__name__,
                                    "message": str(error),
                                },
                                conversation_id,
                            )
                        except Exception:
                            logging.exception("Could not persist the workflow failure event")
                    body = json.dumps({"message": str(error), "error_type": type(error).__name__, "code": getattr(error, "code", None)}, ensure_ascii=False)
                    if client_connected:
                        try:
                            await asyncio.to_thread(send_frame, f"event: error\ndata: {body}\n\n")
                        except ConnectionError:
                            pass
                finally:
                    close_events = getattr(events, "aclose", None)
                    if callable(close_events):
                        try:
                            await close_events()
                        except Exception:
                            logging.exception("Could not close the streamed workflow iterator")

            runtime.run(forward())

        def do_GET(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
            parsed_url = urlparse(self.path)
            path = parsed_url.path
            query = parse_qs(parsed_url.query)
            if path == "/api/health":
                self._json(200, {"status": "ok", "build_id": BUILD_ID, "ui_api_version": 2})
                return
            if path == "/api/agents":
                source = "remote Agent Hub" if supervisor.hub.__class__.__name__ == "RemoteAgentHub" else "local demo catalog"
                self._json(200, {"source": source, "agents": runtime.run(supervisor.agent_catalog_summary())})
                return
            agent_path_parts = path.strip("/").split("/")
            if len(agent_path_parts) == 3 and agent_path_parts[:2] == ["api", "agents"]:
                agent_id = unquote(agent_path_parts[2])
                try:
                    agent = runtime.run(supervisor.agent_details(agent_id))
                    source = "remote Agent Hub" if supervisor.hub.__class__.__name__ == "RemoteAgentHub" else "local demo catalog"
                    self._json(200, {"source": source, "agent": agent})
                except LookupError as error:
                    self._json(404, {"error": str(error)})
                return
            if path == "/api/providers":
                self._json(200, {"providers": list(PROVIDERS)})
                return
            if path == "/api/model-config":
                config = supervisor.model_config.load()
                try:
                    research = {**WebSearch(credentials=supervisor.model_config.credentials).configuration(), "connection_verified": False}
                except (ValueError, CredentialConfigurationError):
                    research = {"provider": "invalid configuration", "credential_configured": False, "connection_verified": False}
                self._json(200, {"config": ModelConfigStore.public(config, supervisor.model_config.credentials), "public_research": research,
                                 "credential_settings_supported": True, "openai_credential": supervisor.model_config.credentials.status()})
                return
            if path == "/api/traces/conversations":
                self._json(200, {"conversations": supervisor.trace_store.list_conversations()})
                return
            if path == "/api/traces/export":
                conversation_id = str((query.get("conversation_id") or [""])[0]).strip()
                if not conversation_id:
                    self._json(400, {"error": "conversation_id is required"})
                    return
                trace = supervisor.trace_store.get_conversation_trace(conversation_id)
                self._json(200 if trace else 404, trace or {"error": "No saved trace found for this conversation ID."})
                return
            if path == "/api/traces/runs":
                conversation_id = str((query.get("conversation_id") or [""])[0]).strip()
                if not conversation_id:
                    self._json(400, {"error": "conversation_id is required"})
                    return
                self._json(200, {"runs": supervisor.trace_store.list_runs(conversation_id)})
                return
            if path == "/api/traces/events":
                run_id = str((query.get("run_id") or [""])[0]).strip()
                if not run_id:
                    self._json(400, {"error": "run_id is required"})
                    return
                try:
                    if query.get('summary') == ['1']:
                        self._json(200, supervisor.trace_store.get_event_page(
                            run_id, int(query.get('after', ['0'])[0]), int(query.get('limit', ['30'])[0]),
                        ))
                    else:
                        self._json(200, {"events": supervisor.trace_store.get_run_events(run_id)})
                except ValueError:
                    self._json(400, {"error": "after and limit must be integers"})
                return
            if path in {"/api/traces/run", "/api/traces/event"}:
                run_id = str(query.get('run_id', [''])[0]).strip()
                if not run_id:
                    self._json(400, {"error": "run_id is required"})
                    return
                if path == '/api/traces/run':
                    record = supervisor.trace_store.get_run_snapshot(run_id)
                else:
                    try:
                        record = supervisor.trace_store.get_event(run_id, int(query.get('event_id', [''])[0]))
                    except ValueError:
                        self._json(400, {"error": "event_id must be an integer"})
                        return
                self._json(200 if record else 404, record or {"error": "Not found"})
                return
            assets = {'/': ('index.html', 'text/html'), '/app.css': ('app.css', 'text/css')}
            template = WEB_ROOT / 'shell.html'
            if template.is_file():
                for name in re.findall(r'<script defer src="/([a-z-]+\.js)"></script>', template.read_text()):
                    assets['/' + name] = (name, 'text/javascript')
            if path in assets:
                filename, content_type = assets[path]
                content = (WEB_ROOT / filename).read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", f"{content_type}; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
                return
            self._json(404, {"error": "Not found"})

        def do_POST(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
            path = urlparse(self.path).path
            agent_profile_prefix = "/api/agents/"
            if path.startswith(agent_profile_prefix) and path.endswith("/profile"):
                try:
                    agent_id = unquote(path[len(agent_profile_prefix):-len("/profile")].strip("/"))
                    payload = self._payload()
                    if set(payload) - {"description", "planner_guidance", "reset"}:
                        raise ValueError("Only role description and planner guidance can be edited; tools and schemas are catalog-controlled")
                    reset = payload.get("reset", False)
                    if not isinstance(reset, bool):
                        raise ValueError("reset must be a boolean")
                    if not reset and (
                        not isinstance(payload.get("description"), str)
                        or not isinstance(payload.get("planner_guidance"), str)
                    ):
                        raise ValueError("description and planner_guidance must be strings")
                    agent = runtime.run(supervisor.save_agent_profile(
                        agent_id,
                        str(payload.get("description", "")),
                        str(payload.get("planner_guidance", "")),
                        reset,
                    ))
                    self._json(200, {"agent": agent})
                except LookupError as error:
                    self._json(404, {"error": str(error)})
                except (ValueError, TypeError, json.JSONDecodeError) as error:
                    self._json(400, {"error": str(error)})
                except Exception as error:
                    self._json(500, {"error": f"Request failed: {error}"})
                return
            if path not in {"/api/chat", "/api/chat/stream", "/api/chat/resume", "/api/chat/resume/stream", "/api/model-config", "/api/model-config/test", "/api/credentials/openai"}:
                self._json(404, {"error": "Not found"})
                return
            try:
                payload = self._payload()
                if path == "/api/credentials/openai":
                    origin = self.headers.get("Origin")
                    if (self.headers.get_content_type() != "application/json"
                            or (origin and (urlparse(origin).scheme not in {"http", "https"} or urlparse(origin).netloc != self.headers.get("Host")))):
                        self._json(403, {"error": "Save credentials from this application's Settings page using JSON."})
                        return
                    if set(payload) != {"api_key"}:
                        raise ValueError("Supply api_key, or null to remove the saved key.")
                    supervisor.model_config.credentials.save_openai(payload["api_key"])
                    self._json(200, {"openai_credential": supervisor.model_config.credentials.status()})
                    return
                if path == "/api/model-config":
                    saved = supervisor.model_config.save(payload)
                    self._json(200, {"config": ModelConfigStore.public(saved, supervisor.model_config.credentials)})
                    return
                if path == "/api/model-config/test":
                    result = runtime.run(supervisor.test_model())
                    self._json(200, {"status": "ok", "response": result})
                    return
                if path == "/api/chat/resume":
                    run_id = str(payload.get("run_id", "")).strip()
                    if not run_id:
                        raise ValueError("A workflow run_id is required to resume")
                    result = runtime.run(supervisor.resume(run_id, _resume_decision(payload)))
                    self._json(200, result)
                    return
                if path == "/api/chat/resume/stream":
                    run_id = str(payload.get("run_id", "")).strip()
                    if not run_id:
                        raise ValueError("A workflow run_id is required to resume")
                    self._stream(supervisor.resume_stream(run_id, _resume_decision(payload)))
                    return

                request = str(payload.get("message", "")).strip()
                context = payload.get("context")
                if context is None:
                    context = {}
                if not request:
                    raise ValueError("Enter a procurement requirement first")
                if not isinstance(context, dict):
                    raise ValueError("Context must be a JSON object")
                supervisor.model_config.credentials.require_model(supervisor.model_config.load())
                if path == "/api/chat/stream":
                    conversation_id = str(payload.get("conversation_id", "")).strip()
                    if not conversation_id:
                        raise ValueError("A conversation_id is required for streamed chat requests")
                    self._stream(
                        supervisor.handle_stream(
                            request,
                            context=context,
                            run_id=payload.get("run_id"),
                            conversation_id=conversation_id,
                        ),
                        conversation_id=conversation_id,
                    )
                    return
                result = runtime.run(supervisor.handle(request, context=context, run_id=payload.get("run_id")))
                self._json(200, result)
            except CredentialConfigurationError as error:
                self._json(409, {"error": str(error), "code": error.code})
            except (ValueError, TypeError, json.JSONDecodeError) as error:
                self._json(400, {"error": str(error)})
            except Exception as error:
                self._json(500, {"error": f"Request failed: {error}"})

        def log_message(self, format: str, *args: Any) -> None:
            return

    ProcurementHandler.async_runtime = runtime
    return ProcurementHandler
