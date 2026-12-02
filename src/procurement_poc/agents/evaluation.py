"""Quote extraction and deterministic evaluation adapters."""
from __future__ import annotations

import asyncio
from typing import Any
from procurement_poc.domain.requirements import evaluation_requirements
from procurement_poc.tools import EvaluationFacade, QuoteExtractionFacade


class VendorBidExtractor:
    def __init__(self, tools: QuoteExtractionFacade) -> None:
        self.tools = tools

    async def run(self, inputs: dict[str, Any]) -> dict[str, Any]:
        # Each invocation receives one item when the planner requests fan-out.
        quote = inputs["quote"]
        return await asyncio.to_thread(self.tools.extract_quote, quote)

class VendorQuoteFileExtractor:
    def __init__(self, tools: QuoteExtractionFacade) -> None:
        self.tools = tools

    async def run(self, inputs: dict[str, Any]) -> dict[str, Any]:
        return await asyncio.to_thread(self.tools.extract_quote_file, str(inputs["quote_file_id"]))

class ComplianceTCOEvaluator:
    def __init__(self, tools: EvaluationFacade) -> None:
        self.tools = tools

    async def run(self, inputs: dict[str, Any]) -> dict[str, Any]:
        bids = inputs["bids"]
        request = str(inputs["request"])
        context = inputs["context"]
        confirmed = inputs["confirmed_requirements"]
        supplier_history = inputs.get("supplier_history", [])
        spend_analysis = inputs.get("historical_spend_analysis")
        requested_shortlist_size = inputs.get("shortlist_size")
        if requested_shortlist_size is None:
            requested_shortlist_size = context.get("shortlist_size")
        shortlist_size = int(requested_shortlist_size) if requested_shortlist_size is not None else None
        scorecard = self.tools.score_bids(bids, evaluation_requirements(confirmed, request), supplier_history, shortlist_size)
        evaluated_bids = [*scorecard["ranked_bids"], *scorecard["unscored_bids"], *scorecard["technical_review_bids"], *scorecard["ineligible_bids"]]
        supplier_names = [supplier.get("name", "") for supplier in supplier_history if isinstance(supplier, dict)]
        supplier_names.extend(str(bid.get("vendor", "")) for bid in evaluated_bids)
        return {
            **scorecard,
            "historical_spend_analysis": spend_analysis,
            "supplier_risks": self.tools.supplier_risks(supplier_names),
            "supplier_names_checked": supplier_names,
            "policy_checks": {
                "policy_snippets": self.tools.search_policy(request),
                "msa": self.tools.lookup_active_msa(str(confirmed["category"])),
            },
        }
