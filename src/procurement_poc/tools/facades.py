"""Least-privilege tool views supplied to registered agents."""
from __future__ import annotations

from typing import Any, TYPE_CHECKING
if TYPE_CHECKING:
    from procurement_poc.tools.runtime import DemoTools


class QuoteExtractionFacade:
    """Least-privilege tool view passed to the untrusted-document worker."""

    def __init__(self, tools: DemoTools) -> None:
        self._tools = tools

    def extract_quote(self, quote: dict[str, Any]) -> dict[str, Any]:
        return self._tools.extract_quote(quote)

    def extract_quote_file(self, quote_file_id: str) -> dict[str, Any]:
        return self._tools.extract_quote_file(quote_file_id)


class RFPPolicyFacade:
    def __init__(self, tools: DemoTools) -> None:
        self._tools = tools

    def search_policy(self, query: str) -> list[str]:
        return self._tools.search_policy(query)

    def lookup_active_msa(self, category: str) -> dict[str, str]:
        return self._tools.lookup_active_msa(category)


class SOPRequirementsFacade:
    def __init__(self, tools: DemoTools) -> None:
        self._tools = tools

    def extract_requirements(self, request: str, context: dict[str, Any]) -> dict[str, Any]:
        return self._tools.extract_sop_requirements(request, context)


class SupplierOutreachFacade:
    def __init__(self, tools: DemoTools) -> None:
        self._tools = tools

    def distribute_rfp(self, rfp: dict[str, Any], suppliers: list[Any]) -> dict[str, Any]:
        return self._tools.simulate_rfp_distribution(rfp, suppliers)


class SupplierHistoryFacade:
    """Read-only vendor-directory and transaction-history capability."""

    def __init__(self, tools: DemoTools) -> None:
        self._tools = tools

    def search_vendor_history(self, request: str, context: dict[str, Any]) -> dict[str, Any]:
        return self._tools.search_vendor_history(request, context)


class EvaluationFacade:
    def __init__(self, tools: DemoTools) -> None:
        self._tools = tools

    @property
    def fx_to_usd(self) -> dict[str, float]:
        return self._tools.fx_to_usd

    def search_policy(self, query: str) -> list[str]:
        return self._tools.search_policy(query)

    def lookup_active_msa(self, category: str) -> dict[str, str]:
        return self._tools.lookup_active_msa(category)

    def score_bids(
        self,
        bids: list[dict[str, Any]],
        confirmed_requirements: dict[str, Any],
        supplier_history: list[dict[str, Any]],
        shortlist_size: int | None = None,
    ) -> dict[str, Any]:
        return self._tools.score_bids(bids, confirmed_requirements, supplier_history, shortlist_size)

    def supplier_risks(self, supplier_names: list[str]) -> list[dict[str, Any]]:
        return self._tools.supplier_risks(supplier_names)


class SpendAnalyticsFacade:
    def __init__(self, tools: DemoTools) -> None:
        self._tools = tools

    def prune_spend_schema(self, question: str) -> list[str]:
        return self._tools.prune_spend_schema(question)

    def safe_spend_query(self, columns: list[str], tenant_id: str) -> str:
        return self._tools.safe_spend_query(columns, tenant_id)

    def execute_spend_demo(self, sql: str) -> list[dict[str, Any]]:
        return self._tools.execute_spend_demo(sql)


class ProcurementSpendFacade:
    """Narrow read-only facade for procurement transaction-spend benchmarking."""

    def __init__(self, tools: DemoTools) -> None:
        self._tools = tools

    def analyze_historical_spend(
        self,
        question: str,
        tenant_id: str,
        vendor_ids: list[str] | None = None,
        category: str | None = None,
    ) -> dict[str, Any]:
        return self._tools.analyze_historical_spend(question, tenant_id, vendor_ids, category)

