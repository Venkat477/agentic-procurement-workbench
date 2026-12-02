"""Bounded same-conversation context and receipt-backed result projection."""
from __future__ import annotations

import json
from typing import Any
from procurement_poc.storage.sqlite_utils import sqlite_connection


class TraceConversationMemory:
    @staticmethod
    def _compact_memory_value(value: Any, depth: int = 0) -> Any:
        """Keep conversational memory useful without carrying raw document payloads."""
        omitted = {
            "prompt", "messages", "tool_calls", "raw_text", "source_text",
            "verbatim_text", "verbatim_quote", "source_excerpt", "file_content",
            "full_text", "document_text", "ocr_text", "request_headers",
        }
        if depth >= 6:
            return "[nested detail omitted]"
        if isinstance(value, dict):
            return {
                str(key): TraceConversationMemory._compact_memory_value(child, depth + 1)
                for key, child in list(value.items())[:30]
                if str(key).casefold() not in omitted
                and not str(key).casefold().startswith(("raw_", "verbatim_", "ocr_"))
            }
        if isinstance(value, list):
            items = [TraceConversationMemory._compact_memory_value(item, depth + 1) for item in value[:10]]
            if len(value) > 10:
                items.append(f"[{len(value) - 10} more items omitted]")
            return items
        if isinstance(value, str):
            return value if len(value) <= 1400 else value[:1400] + "…[truncated]"
        if value is None or isinstance(value, (bool, int, float)):
            return value
        return str(value)[:500]

    @staticmethod
    def _approved_result_projection(result: dict[str, Any], paths: list[str]) -> dict[str, Any]:
        """Retain only registered downstream fields for an approved memory artifact."""
        normalized_paths = [str(path).strip(".") for path in paths]
        if not normalized_paths or "" in normalized_paths:
            return TraceConversationMemory._compact_memory_value(result)

        projected: dict[str, Any] = {}
        if "buyer_approved" in result:
            projected["buyer_approved"] = result["buyer_approved"]

        def merge(target: dict[str, Any], source: dict[str, Any]) -> None:
            for key, value in source.items():
                if isinstance(value, dict) and isinstance(target.get(key), dict):
                    merge(target[key], value)
                elif key not in target:
                    target[key] = value

        for path in normalized_paths:
            parts = path.split(".") if path else []
            value: Any = result
            try:
                for part in parts:
                    if isinstance(value, dict):
                        value = value[part]
                    elif isinstance(value, list):
                        value = value[int(part)]
                    else:
                        raise KeyError(part)
            except (KeyError, IndexError, TypeError, ValueError):
                continue
            nested: Any = value
            for part in reversed(parts):
                nested = {part: nested}
            if isinstance(nested, dict):
                merge(projected, nested)
        return TraceConversationMemory._compact_memory_value(projected)

    def recent_conversation_memory(
        self,
        conversation_id: str,
        limit: int = 3,
        approved_result_paths: dict[str, list[str]] | None = None,
    ) -> dict[str, Any]:
        """Return bounded result and clarification context for one local conversation."""
        resolved_id = str(conversation_id or "").strip()
        if not resolved_id:
            return {"latest": None, "previous": [], "approved_agent_results": []}
        bounded_limit = max(1, min(int(limit), 3))
        with sqlite_connection(self.path, timeout=self.SQLITE_TIMEOUT_SECONDS) as connection:
            rows = connection.execute(
                """SELECT events.run_id, runs.requirement, events.payload_json
                   FROM workflow_trace_events events
                   JOIN workflow_trace_runs runs ON runs.run_id = events.run_id
                   WHERE events.conversation_id = ? AND events.event_name = 'workflow_result'
                   ORDER BY events.event_id DESC LIMIT 30""",
                (resolved_id,),
            ).fetchall()
            approval_rows = connection.execute(
                """SELECT run_id, payload_json
                   FROM workflow_trace_events
                   WHERE conversation_id = ? AND event_name = 'approval_granted'
                   ORDER BY event_id DESC LIMIT 100""",
                (resolved_id,),
            ).fetchall()

            # Approved artifacts have a longer useful lifetime than ordinary
            # conversational turns. Fetch the latest result snapshots for runs
            # with approval receipts separately so routine follow-up runs cannot
            # evict a still-relevant approval from the three-turn memory window.
            approved_run_ids = list(dict.fromkeys(str(row[0]) for row in approval_rows if row[0]))
            approved_result_rows = []
            if approved_run_ids:
                placeholders = ",".join("?" for _ in approved_run_ids)
                approved_result_rows = connection.execute(
                    f"""SELECT events.event_id, events.run_id, runs.requirement, events.payload_json
                        FROM workflow_trace_events events
                        JOIN workflow_trace_runs runs ON runs.run_id = events.run_id
                        WHERE events.conversation_id = ?
                          AND events.event_name = 'workflow_result'
                          AND events.run_id IN ({placeholders})
                        ORDER BY events.event_id DESC""",
                    (resolved_id, *approved_run_ids),
                ).fetchall()

        # A memory summary is not itself proof of approval. Only runtime-written
        # approval_granted events are used to expose prior outputs as eligible
        # sources for later workflow steps.
        approved_step_receipts: set[tuple[str, str, str]] = set()
        approval_event_order: list[tuple[str, str, str]] = []
        for run_id, payload_json in approval_rows:
            try:
                event = json.loads(payload_json)
            except (TypeError, json.JSONDecodeError):
                continue
            if not isinstance(event, dict):
                continue
            step_id = str(event.get("step_id") or "").strip()
            agent_id = str(event.get("agent_id") or "").strip()
            if step_id and agent_id:
                receipt = (str(run_id), step_id, agent_id)
                approved_step_receipts.add(receipt)
                if receipt not in approval_event_order:
                    approval_event_order.append(receipt)

        result_by_run: dict[str, tuple[str, Any]] = {}
        for _event_id, run_id, requirement, payload_json in approved_result_rows:
            run_id = str(run_id)
            if run_id not in result_by_run:
                result_by_run[run_id] = (str(requirement or ""), payload_json)

        approved_artifacts: list[dict[str, Any]] = []
        seen_approved_agents: set[str] = set()
        for run_id, step_id, agent_id in approval_event_order:
            if not agent_id or (approved_result_paths is not None and agent_id not in approved_result_paths):
                continue
            if agent_id in seen_approved_agents:
                continue
            result_record = result_by_run.get(run_id)
            if result_record is None:
                continue
            requirement, payload_json = result_record
            try:
                event = json.loads(payload_json)
                result = event.get("data") if isinstance(event, dict) else None
            except (TypeError, json.JSONDecodeError):
                continue
            if not isinstance(result, dict):
                continue
            outputs = result.get("outputs") or {}
            output = outputs.get(step_id) if isinstance(outputs, dict) else None
            source_result = output.get("result") if isinstance(output, dict) else None
            output_agent_id = str(output.get("agent_id") or "") if isinstance(output, dict) else ""
            if output_agent_id and output_agent_id != agent_id:
                continue
            if not isinstance(source_result, dict) or source_result.get("buyer_approved") is not True:
                continue
            if len(approved_artifacts) >= 12:
                break
            seen_approved_agents.add(agent_id)
            approved_artifacts.append({
                "agent_id": agent_id,
                "step_id": step_id,
                "run_id": run_id,
                "requirement": requirement[:700],
                "approval_verified": True,
                "result": self._approved_result_projection(
                    source_result,
                    (approved_result_paths or {}).get(agent_id, []),
                ),
            })

        for receipt_index, approved_result in enumerate(approved_artifacts):
            approved_result["result_ref"] = f"memory.approved_agent_results.{receipt_index}.result"

        turns: list[dict[str, Any]] = []
        seen_runs: set[str] = set()
        for run_id, requirement, payload_json in rows:
            run_id = str(run_id)
            if run_id in seen_runs:
                continue
            seen_runs.add(run_id)
            try:
                event = json.loads(payload_json)
                result = event.get("data") if isinstance(event, dict) else None
            except (TypeError, json.JSONDecodeError):
                continue
            if not isinstance(result, dict) or result.get("status") not in {"completed", "needs_clarification"}:
                continue
            outputs = result.get("outputs") or {}
            plan_agents = {
                str(step.get("step_id")): str(step.get("agent_id") or "")
                for step in result.get("plan", [])
                if isinstance(step, dict) and step.get("step_id")
            }
            approved_agent_results = []
            if isinstance(outputs, dict):
                for step_id, output in outputs.items():
                    if not isinstance(output, dict):
                        continue
                    agent_id = str(output.get("agent_id") or plan_agents.get(str(step_id)) or "")
                    source_result = output.get("result")
                    if (
                        (run_id, str(step_id), agent_id) in approved_step_receipts
                        and agent_id
                        and isinstance(source_result, dict)
                        and source_result.get("buyer_approved") is True
                        and (approved_result_paths is None or agent_id in approved_result_paths)
                    ):
                        approved_agent_results.append({
                            "agent_id": agent_id,
                            "step_id": str(step_id),
                            "run_id": run_id,
                            "requirement": str(result.get("requirement") or requirement or "")[:700],
                            "approval_verified": True,
                            "result": self._approved_result_projection(
                                source_result,
                                (approved_result_paths or {}).get(agent_id, []),
                            ),
                        })
            turn = {
                "status": result.get("status"),
                "requirement": result.get("requirement") or requirement or "",
                "answer": result.get("answer") or "",
                "outputs": outputs,
                "approved_agent_results": approved_agent_results,
            }
            turns.append(self._compact_memory_value(turn))
            if len(turns) >= bounded_limit:
                break

        turns.reverse()
        for index, turn in enumerate(turns):
            turn_ref = "memory.latest" if index == len(turns) - 1 else f"memory.previous.{index}"
            for receipt_index, approved_result in enumerate(turn.get("approved_agent_results", [])):
                approved_result["result_ref"] = f"{turn_ref}.approved_agent_results.{receipt_index}.result"
        memory = {
            "latest": turns[-1] if turns else None,
            "previous": turns[:-1],
            "approved_agent_results": approved_artifacts,
        }
        encoded = json.dumps(memory, ensure_ascii=False, default=str)
        if len(encoded) > 18000 and memory["previous"]:
            memory["previous"] = []
            encoded = json.dumps(memory, ensure_ascii=False, default=str)
        if len(encoded) > 18000 and turns:
            latest = turns[-1]
            latest_summary = {
                "requirement": str(latest.get("requirement", ""))[:700],
                "status": latest.get("status"),
                "answer": str(latest.get("answer", ""))[:1800],
                "outputs": "Prior result details omitted because they exceed the conversation memory limit.",
                "approved_agent_results": [],
            }
            memory = {
                "latest": latest_summary,
                "previous": [],
                "approved_agent_results": approved_artifacts,
            }
            # Keep runtime-verified approval artifacts when they fit the memory
            # budget. If a full registered result is too large, omit it and let
            # planning schedule its registered producer again.
            for receipt in latest.get("approved_agent_results", []):
                candidate = dict(receipt)
                candidate["result_ref"] = f"memory.latest.approved_agent_results.{len(latest_summary['approved_agent_results'])}.result"
                latest_summary["approved_agent_results"].append(candidate)
                encoded = json.dumps(memory, ensure_ascii=False, default=str)
                if len(encoded) > 18000:
                    latest_summary["approved_agent_results"].pop()
            # Keep the independently receipt-backed index ahead of ordinary
            # turn summaries. Bound it further only when its projected results
            # alone exceed the memory budget.
            while len(json.dumps(memory, ensure_ascii=False, default=str)) > 18000 and memory["approved_agent_results"]:
                memory["approved_agent_results"].pop()
            for receipt_index, approved_result in enumerate(memory["approved_agent_results"]):
                approved_result["result_ref"] = f"memory.approved_agent_results.{receipt_index}.result"
        return memory
