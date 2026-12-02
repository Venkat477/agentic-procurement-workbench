"""Planner-disabled demonstrations, not connected product capabilities."""
from __future__ import annotations

import json
from typing import Any
from procurement_poc.tools import SpendAnalyticsFacade


class SpendNL2SQLAnalyst:
    def __init__(self, tools: SpendAnalyticsFacade) -> None:
        self.tools = tools

    async def run(self, inputs: dict[str, Any]) -> dict[str, Any]:
        question = str(inputs["question"])
        context = inputs["context"]
        tenant_id = str(context.get("tenant_id", "demo-tenant"))
        columns = self.tools.prune_spend_schema(question)
        sql = self.tools.safe_spend_query(columns, tenant_id)
        rows = self.tools.execute_spend_demo(sql)[:15]
        return {"pruned_columns": columns, "sql_plan": sql, "preview": rows, "row_count_returned": len(rows), "tenant_id": tenant_id}

class ContextMemoryCompactor:
    async def run(self, inputs: dict[str, Any]) -> dict[str, Any]:
        request = str(inputs["request"])
        context = inputs["context"]
        compacted_request, compacted_context, stats = self.compact(request, context)
        return {"compacted_request": compacted_request, "compacted_context": compacted_context, **stats}

    def compact(self, request: str, context: dict[str, Any], watermark_tokens: int = 1200) -> tuple[str, dict[str, Any], dict[str, Any]]:
        serialized = json.dumps({"request": request, "context": context}, default=str)
        estimated_tokens = max(1, len(serialized) // 4)
        if estimated_tokens <= watermark_tokens:
            return request, context, {"compacted": False, "estimated_tokens": estimated_tokens}
        # Drop stale conversation/tool payloads while keeping active request inputs intact.
        compact_context = {key: value for key, value in context.items() if key not in {"conversation_history", "tool_messages"}}
        compact_context["rolling_summary"] = str(context.get("rolling_summary", "Prior conversation/tool payloads compacted."))[:800]
        return request[:4000], compact_context, {"compacted": True, "estimated_tokens": estimated_tokens, "watermark_tokens": watermark_tokens}

class OfflineSOPIngestionAgent:
    async def run(self, inputs: dict[str, Any]) -> dict[str, Any]:
        document_name = str(inputs["document_name"])
        content = str(inputs["content"])
        tenant_id = str(inputs["tenant_id"])
        # Placeholder for parser, canonical resolver, ACL assignment, and index writers.
        if not tenant_id:
            raise ValueError("Tenant ID is required for ingestion")
        return {
            "document": document_name,
            "tenant_id": tenant_id,
            "status": "demo_indexed",
            "extracted_entity_count": min(12, len(content.split())),
            "targets": ["hybrid_search", "supplier_graph", "spend_schema_catalog"],
        }
