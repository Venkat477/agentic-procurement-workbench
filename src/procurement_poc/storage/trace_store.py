from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from procurement_poc.storage.sqlite_utils import sqlite_connection
from procurement_poc.storage.trace_memory import TraceConversationMemory


class WorkflowTraceStore(TraceConversationMemory):
    """Persists UI traces separately from the LangGraph checkpoint database."""

    SQLITE_TIMEOUT_SECONDS = 30

    def __init__(self, database_path: str | Path, legacy_database_path: str | Path | None = None) -> None:
        self.path = Path(database_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._write_lock = threading.RLock()
        with sqlite_connection(self.path, timeout=self.SQLITE_TIMEOUT_SECONDS) as connection:
            connection.execute("PRAGMA busy_timeout = 30000")
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute("PRAGMA synchronous = NORMAL")
            connection.execute(
                """CREATE TABLE IF NOT EXISTS workflow_trace_runs (
                    run_id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    requirement TEXT,
                    status TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    usage_json TEXT
                )"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS workflow_trace_events (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id TEXT NOT NULL,
                    run_id TEXT NOT NULL,
                    event_name TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                )"""
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_trace_runs_conversation ON workflow_trace_runs(conversation_id, updated_at DESC)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_trace_events_run ON workflow_trace_events(run_id, event_id)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_trace_events_conversation ON workflow_trace_events(conversation_id, event_id)"
            )
            connection.execute(
                "CREATE TABLE IF NOT EXISTS trace_migrations (source_path TEXT PRIMARY KEY, migrated_at TEXT NOT NULL)"
            )
        if legacy_database_path is not None:
            self._migrate_legacy_traces(legacy_database_path)

    def _migrate_legacy_traces(self, legacy_database_path: str | Path) -> None:
        legacy_path = Path(legacy_database_path)
        if not legacy_path.exists() or legacy_path.resolve() == self.path.resolve():
            return
        with sqlite_connection(self.path, timeout=self.SQLITE_TIMEOUT_SECONDS) as connection:
            connection.execute("PRAGMA busy_timeout = 30000")
            connection.execute("ATTACH DATABASE ? AS legacy", (str(legacy_path),))
            migration_key = str(legacy_path.resolve())
            if connection.execute(
                "SELECT 1 FROM trace_migrations WHERE source_path = ?", (migration_key,)
            ).fetchone():
                return
            legacy_tables = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM legacy.sqlite_master WHERE type = 'table'"
                ).fetchall()
            }
            if not {"workflow_trace_runs", "workflow_trace_events"} <= legacy_tables:
                return
            connection.execute(
                "INSERT OR IGNORE INTO workflow_trace_runs SELECT * FROM legacy.workflow_trace_runs"
            )
            connection.execute(
                "INSERT OR IGNORE INTO workflow_trace_events SELECT * FROM legacy.workflow_trace_events"
            )
            connection.execute(
                "INSERT INTO trace_migrations (source_path, migrated_at) VALUES (?, ?)",
                (migration_key, datetime.now(timezone.utc).isoformat()),
            )

    @staticmethod
    def _normalize_trace_metrics(event: dict[str, Any]) -> dict[str, Any]:
        if event.get("kind") != "trace_event":
            return event
        usage = event.get("usage") if isinstance(event.get("usage"), dict) else {}
        event.setdefault("latency_ms", event.get("duration_ms"))
        event.setdefault("input_tokens", usage.get("input_tokens"))
        event.setdefault("output_tokens", usage.get("output_tokens"))
        event.setdefault("estimated_cost_usd", usage.get("estimated_cost_usd"))
        event_name = str(event.get("event") or "")
        has_model = bool(event.get("provider") or event.get("model"))
        if event.get("latency_ms") is not None:
            latency_status = "measured"
        elif event_name.endswith("_started"):
            latency_status = "pending"
        elif has_model:
            latency_status = "unavailable"
        else:
            latency_status = "not_applicable"
        event.setdefault("latency_status", latency_status)
        if event_name == "workflow_usage_summary":
            metrics_status = "aggregate"
        elif has_model and event_name.endswith("_started"):
            metrics_status = "pending"
        elif has_model and event.get("input_tokens") is None and event.get("output_tokens") is None:
            metrics_status = "usage_unavailable"
        elif has_model and event.get("estimated_cost_usd") is None:
            metrics_status = "cost_unavailable" if event_name in {"agent_model_completed", "agent_model_failed"} else "cost_rate_unconfigured"
        elif has_model:
            metrics_status = "available"
        else:
            metrics_status = "not_applicable"
        event.setdefault("metrics_status", metrics_status)
        if has_model:
            event.setdefault("model_call_id", event.get("call_id"))
        return event

    def record_event(self, payload: dict[str, Any], conversation_id: str | None = None) -> dict[str, Any]:
        """Store one streamed event and return it enriched with its conversation ID."""
        event = dict(payload)
        result = event.get("data") if isinstance(event.get("data"), dict) else {}
        run_id = str(event.get("run_id") or result.get("run_id") or "").strip()
        if not run_id or event.get("kind") not in {"trace_event", "workflow_result"}:
            return event

        event = self._normalize_trace_metrics(event)

        timestamp = str(event.get("timestamp") or datetime.now(timezone.utc).isoformat())
        event_name = str(event.get("event") or ("workflow_result" if event.get("kind") == "workflow_result" else "unknown"))
        requirement: str | None = None
        request_details = event.get("request")
        if event_name == "workflow_started" and isinstance(request_details, dict):
            requirement_value = request_details.get("requirement")
            if requirement_value is not None:
                requirement = str(requirement_value)

        status = None
        if event_name in {"workflow_started", "workflow_resumed"}:
            status = "running"
        if event_name == "workflow_completed":
            status = str(event.get("status") or "completed")
        if event.get("kind") == "workflow_result":
            status = str(result.get("status") or "completed")
        if event_name in {"request_failed", "workflow_node_failed", "planner_llm_failed", "outcome_review_failed", "synthesis_failed"}:
            status = "failed"
        usage = event.get("usage") if event_name == "workflow_usage_summary" else None
        usage_json = json.dumps(usage, ensure_ascii=False, default=str) if isinstance(usage, dict) else None

        with self._write_lock, sqlite_connection(self.path, timeout=self.SQLITE_TIMEOUT_SECONDS) as connection:
            connection.execute("PRAGMA busy_timeout = 30000")
            previous = connection.execute(
                "SELECT conversation_id FROM workflow_trace_runs WHERE run_id = ?", (run_id,)
            ).fetchone()
            resolved_conversation_id = str(
                (previous[0] if previous else None)
                or conversation_id
                or event.get("conversation_id")
                or ""
            ).strip()
            if not resolved_conversation_id:
                return event

            event["conversation_id"] = resolved_conversation_id
            if result:
                result["conversation_id"] = resolved_conversation_id
                event["data"] = result

            connection.execute(
                """INSERT INTO workflow_trace_runs
                    (run_id, conversation_id, requirement, status, created_at, updated_at, usage_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(run_id) DO UPDATE SET
                        requirement = COALESCE(excluded.requirement, workflow_trace_runs.requirement),
                        status = COALESCE(excluded.status, workflow_trace_runs.status),
                        updated_at = excluded.updated_at,
                        usage_json = COALESCE(excluded.usage_json, workflow_trace_runs.usage_json)""",
                (run_id, resolved_conversation_id, requirement, status, timestamp, timestamp, usage_json),
            )
            connection.execute(
                """INSERT INTO workflow_trace_events
                    (conversation_id, run_id, event_name, timestamp, payload_json)
                    VALUES (?, ?, ?, ?, ?)""",
                (
                    resolved_conversation_id,
                    run_id,
                    event_name,
                    timestamp,
                    json.dumps(event, ensure_ascii=False, default=str),
                ),
            )
        return event

    def list_conversations(self, limit: int = 100) -> list[dict[str, Any]]:
        bounded_limit = max(1, min(int(limit), 500))
        with sqlite_connection(self.path, timeout=self.SQLITE_TIMEOUT_SECONDS) as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                """SELECT conversation_id,
                          (SELECT requirement FROM workflow_trace_runs latest
                           WHERE latest.conversation_id = grouped.conversation_id
                           ORDER BY updated_at DESC LIMIT 1) AS title,
                          COUNT(*) AS run_count,
                          MIN(created_at) AS created_at,
                          MAX(updated_at) AS updated_at
                   FROM workflow_trace_runs grouped
                   GROUP BY conversation_id
                   ORDER BY MAX(updated_at) DESC
                   LIMIT ?""",
                (bounded_limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    def list_runs(self, conversation_id: str) -> list[dict[str, Any]]:
        with sqlite_connection(self.path, timeout=self.SQLITE_TIMEOUT_SECONDS) as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                """SELECT runs.run_id, runs.conversation_id, runs.requirement, runs.status,
                          runs.created_at, runs.updated_at, runs.usage_json,
                          COUNT(events.event_id) AS event_count
                   FROM workflow_trace_runs runs
                   LEFT JOIN workflow_trace_events events ON events.run_id = runs.run_id
                   WHERE runs.conversation_id = ?
                   GROUP BY runs.run_id
                   ORDER BY runs.created_at DESC""",
                (conversation_id,),
            ).fetchall()
            records = [dict(row) for row in rows]
            for record in records:
                record["usage"] = json.loads(record.pop("usage_json")) if record.get("usage_json") else None
            return records

    def conversation_id_for_run(self, run_id: str) -> str | None:
        """Look up the local conversation that owns a checkpointed run."""
        with sqlite_connection(self.path, timeout=self.SQLITE_TIMEOUT_SECONDS) as connection:
            row = connection.execute(
                "SELECT conversation_id FROM workflow_trace_runs WHERE run_id = ?",
                (str(run_id),),
            ).fetchone()
        return str(row[0]) if row and row[0] else None

    def get_conversation_trace(self, conversation_id: str) -> dict[str, Any] | None:
        """Export every stored payload in one consistent, read-only snapshot."""
        with sqlite_connection(self.path, timeout=self.SQLITE_TIMEOUT_SECONDS) as connection:
            connection.row_factory = sqlite3.Row
            connection.execute("BEGIN")
            rows = connection.execute(
                "SELECT * FROM workflow_trace_runs WHERE conversation_id = ? ORDER BY created_at, run_id",
                (conversation_id,),
            ).fetchall()
            if not rows:
                return None
            runs = {}
            for row in rows:
                run = dict(row)
                usage = run.pop("usage_json")
                run.update(usage=json.loads(usage) if usage else None, events=[])
                runs[run["run_id"]] = run
            events = connection.execute(
                """SELECT events.event_id, events.run_id, events.event_name, events.timestamp, events.payload_json
                   FROM workflow_trace_events events
                   JOIN workflow_trace_runs runs ON runs.run_id = events.run_id
                   WHERE runs.conversation_id = ? ORDER BY events.event_id""",
                (conversation_id,),
            )
            for event in events:
                runs[event["run_id"]]["events"].append({
                    "event_id": event["event_id"], "event_name": event["event_name"],
                    "timestamp": event["timestamp"], "payload": json.loads(event["payload_json"]),
                })
            for run in runs.values():
                run["event_count"] = len(run["events"])
        return {
            "schema_version": 1, "export_scope": "conversation", "conversation_id": conversation_id,
            "exported_at": datetime.now(timezone.utc).isoformat(), "run_count": len(runs),
            "event_count": sum(run["event_count"] for run in runs.values()), "runs": list(runs.values()),
        }

    def get_run_events(self, run_id: str) -> list[dict[str, Any]]:
        with sqlite_connection(self.path, timeout=self.SQLITE_TIMEOUT_SECONDS) as connection:
            rows = connection.execute(
                "SELECT payload_json FROM workflow_trace_events WHERE run_id = ? ORDER BY event_id",
                (run_id,),
            ).fetchall()
            return [self._normalize_trace_metrics(json.loads(row[0])) for row in rows]

    def get_event_page(self, run_id: str, after: int = 0, limit: int = 30) -> dict[str, Any]:
        """Small event summaries; full prompts/results are fetched only on expansion."""
        limit = max(1, min(int(limit), 100))
        with sqlite_connection(self.path, timeout=self.SQLITE_TIMEOUT_SECONDS) as connection:
            rows = connection.execute(
                "SELECT event_id, payload_json FROM workflow_trace_events "
                "WHERE run_id = ? AND event_id > ? ORDER BY event_id LIMIT ?",
                (run_id, max(0, int(after)), limit + 1),
            ).fetchall()
        keys = {"event", "kind", "timestamp", "agent_name", "step_id", "provider", "model",
                "latency_ms", "latency_status", "input_tokens", "output_tokens",
                "estimated_cost_usd", "metrics_status", "parallel_group_size", "fan_out_index"}
        events = []
        for event_id, payload in rows[:limit]:
            event = self._normalize_trace_metrics(json.loads(payload))
            events.append({"event_id": event_id, **{key: event[key] for key in keys if key in event}})
        return {"events": events, "next_after": events[-1]["event_id"] if len(rows) > limit else None}

    def get_event(self, run_id: str, event_id: int) -> dict[str, Any] | None:
        with sqlite_connection(self.path, timeout=self.SQLITE_TIMEOUT_SECONDS) as connection:
            row = connection.execute(
                "SELECT payload_json FROM workflow_trace_events WHERE run_id = ? AND event_id = ?",
                (run_id, event_id),
            ).fetchone()
        return self._normalize_trace_metrics(json.loads(row[0])) if row else None

    def get_run_snapshot(self, run_id: str) -> dict[str, Any] | None:
        """Restore the latest buyer result without downloading the full trace.

        Never expose an old approval while a newer request is running or failed.
        Recovery is read-only; only the existing resume API can mutate checkpoints.
        """
        with sqlite_connection(self.path, timeout=self.SQLITE_TIMEOUT_SECONDS) as connection:
            connection.row_factory = sqlite3.Row
            run = connection.execute(
                "SELECT run_id, conversation_id, requirement, status, updated_at "
                "FROM workflow_trace_runs WHERE run_id = ?", (run_id,),
            ).fetchone()
            if run is None:
                return None
            saved = connection.execute(
                "SELECT event_id, payload_json FROM workflow_trace_events "
                "WHERE run_id = ? AND event_name = 'workflow_result' ORDER BY event_id DESC LIMIT 1",
                (run_id,),
            ).fetchone()
            later = connection.execute(
                "SELECT event_name, payload_json FROM workflow_trace_events "
                "WHERE run_id = ? AND event_id > ? AND event_name IN "
                "('workflow_resumed', 'workflow_node_failed', 'request_failed') ORDER BY event_id",
                (run_id, saved['event_id'] if saved else 0),
            ).fetchall()
        result = json.loads(saved['payload_json']).get('data') if saved else None
        snapshot = {"run": dict(run), "result": None, "retryable": False}
        if result and result.get('status') == run['status'] and not later:
            # Preserve decision evidence and input schemas; omit diagnostic duplication.
            result = {key: value for key, value in result.items()
                      if key not in {"events", "selected_agent_details", "run_manifest"}}
            result["plan"] = [
                {**step, "agent": {key: value for key, value in (step.get("agent") or {}).items()
                                   if key in {"name", "approval_after", "approval_after_condition", "input_gate"}}}
                for step in result.get("plan", [])
            ]
            snapshot["result"] = result
        if run['status'] == 'failed':
            for event in reversed(later):
                payload = json.loads(event['payload_json'])
                if event['event_name'] == 'workflow_node_failed':
                    nodes = payload.get('retryable_nodes') or []
                    snapshot['retryable'] = bool(nodes) and set(nodes) <= {'plan', 'outcome_review', 'finalize'}
                    break
                if event['event_name'] == 'request_failed' and str(payload.get('message', '')).startswith('Outcome review input exceeds'):
                    snapshot['retryable'] = True
                    break
        return snapshot
