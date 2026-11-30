"""Tool-call events shared by local adapters and public research."""
from __future__ import annotations

import uuid
from time import perf_counter
from typing import Any

from langgraph.config import get_stream_writer


def _traced_tool_call(tool_id: str, request: Any, operation: Any) -> Any:
    try:
        writer = get_stream_writer()
    except Exception:
        writer = None
    call_id = str(uuid.uuid4())
    started = perf_counter()
    if writer:
        try:
            writer({"kind": "trace_event", "event": "tool_started", "call_id": call_id, "tool_id": tool_id, "request": request, "message": f"Started tool {tool_id}."})
        except Exception:
            pass
    try:
        response = operation()
    except Exception as error:
        if writer:
            try:
                writer({
                    "kind": "trace_event", "event": "tool_failed", "call_id": call_id, "tool_id": tool_id,
                    "duration_ms": round((perf_counter() - started) * 1000, 1), "error_type": type(error).__name__,
                    "error_message": str(error)[:4000], "message": f"Tool {tool_id} failed ({type(error).__name__}).",
                })
            except Exception:
                pass
        raise
    if writer:
        try:
            duration_ms = round((perf_counter() - started) * 1000, 1)
            writer({
                "kind": "trace_event", "event": "tool_completed", "call_id": call_id, "tool_id": tool_id,
                "duration_ms": duration_ms, "response": response, "message": f"Tool {tool_id} completed in {duration_ms} ms.",
            })
        except Exception:
            pass
    return response

