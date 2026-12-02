"""Local supplier discovery, response intake and approved simulated distribution."""
from __future__ import annotations

from typing import Any
from procurement_poc.domain.distribution import approved_recipients, distribution_outcome
from procurement_poc.tools import SupplierHistoryFacade, SupplierOutreachFacade


class SupplierOutreachCoordinator:
    def __init__(self, tools: SupplierOutreachFacade) -> None:
        self.tools = tools

    async def run(self, inputs: dict[str, Any]) -> dict[str, Any]:
        rfp = inputs["rfp"]
        suppliers = inputs["suppliers"]
        if not suppliers or rfp.get("status") == "blocked_no_qualified_suppliers":
            return distribution_outcome(rfp, [], {
                "dispatch_id": None,
                "dispatch_status": "not_dispatched_no_qualified_suppliers",
                "supplier_count": 0,
                "recipients": [],
                "message": "No qualified suppliers were available; no distribution was recorded.",
            })
        approved = approved_recipients(rfp, suppliers)
        # The graph reaches this agent only after the final RFP approval gate.
        return distribution_outcome(rfp, approved, self.tools.distribute_rfp(rfp, approved))

class VendorDiscoveryHistoryAnalyst:
    def __init__(self, tools: SupplierHistoryFacade) -> None:
        self.tools = tools

    async def run(self, inputs: dict[str, Any]) -> dict[str, Any]:
        context = dict(inputs.get("context", {}))
        if inputs.get("confirmed_requirements") is not None:
            context["confirmed_requirements"] = inputs["confirmed_requirements"]
        return self.tools.search_vendor_history(str(inputs["request"]), context)

class VendorResponseIntake:
    async def run(self, inputs: dict[str, Any]) -> dict[str, Any]:
        dispatch = inputs["dispatch"]
        return {
            "status": "awaiting_vendor_quotes",
            "dispatch_id": dispatch.get("dispatch_id"),
            "supplier_count": dispatch.get("supplier_count"),
            "next_input": "vendor_quotes",
            "message": "Waiting for supplier responses. Submit the received quotes to continue extraction and evaluation.",
        }
