"""Read-only historical spend context over the sample corpus."""
from __future__ import annotations

import asyncio
from typing import Any


class ProcurementSpendAnalyst:
    """Summarizes approved spend for a tenant and optional discovered vendors."""

    def __init__(self, tools: Any) -> None:
        self.tools = tools

    async def run(self, inputs: dict[str, Any]) -> dict[str, Any]:
        return await asyncio.to_thread(
            self.tools.analyze_historical_spend,
            str(inputs["question"]),
            str(inputs["tenant_id"]),
            inputs.get("vendor_ids"),
            str(inputs["category"]) if inputs.get("category") else None,
        )
