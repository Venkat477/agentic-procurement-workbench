"""Suppliers adapters for the local synthetic procurement corpus."""
from __future__ import annotations

import json
import uuid
from typing import Any

from procurement_poc.storage.quote_repository import SampleVendorQuoteRepository
from procurement_poc.domain.distribution import approved_recipients, rfp_digest
from procurement_poc.tools.tracing import _traced_tool_call

def _rank_supplier_history(
    suppliers: list[dict[str, Any]], factor_weights: dict[str, Any]
) -> list[dict[str, Any]]:
    """Rank historical suppliers only when every buyer-approved score factor exists."""
    ranked: list[dict[str, Any]] = []
    for supplier in suppliers:
        if not isinstance(supplier, dict):
            continue
        on_time = supplier.get("on_time_delivery_rate")
        defect_rate = supplier.get("defect_rate")
        response_rate = supplier.get("quote_response_rate")
        factors = {
            "on_time_delivery": on_time,
            "quality": 1.0 - float(defect_rate) if isinstance(defect_rate, (int, float)) else None,
            "quote_responsiveness": response_rate,
        }
        complete = (
            all(isinstance(value, (int, float)) for value in factors.values())
            and all(isinstance(factor_weights.get(key), (int, float)) for key in factors)
        )
        score = (
            round(sum(float(factors[key]) * float(factor_weights[key]) for key in factors), 2)
            if complete else None
        )
        ranked.append({
            "vendor_id": supplier.get("vendor_id"),
            "name": supplier.get("name"),
            "email": supplier.get("email"),
            "category": supplier.get("category"),
            "regions": supplier.get("regions", []),
            "transaction_count": int(supplier.get("transaction_count", 0) or 0),
            "history_status": supplier.get("history_status", "no_verified_history"),
            "history_score": score,
            "score_factors": factors,
            "ranking_basis": "confirmed historical_performance weights only; current quote compliance is assessed separately",
        })
    ranked.sort(key=lambda row: (
        row["history_score"] is None,
        -(row["history_score"] if row["history_score"] is not None else 0.0),
        -row["transaction_count"],
        str(row.get("vendor_id") or ""),
    ))
    for index, supplier in enumerate(ranked, start=1):
        supplier["history_rank"] = index if supplier["history_score"] is not None else None
    return ranked


class SupplierTools:
    def search_vendor_history(self, request: str, context: dict[str, Any]) -> dict[str, Any]:
        def search() -> dict[str, Any]:
            query_text = f"{request} {json.dumps(context, ensure_ascii=False, default=str)}".casefold()
            confirmed = context.get("confirmed_requirements", {})
            confirmed = confirmed if isinstance(confirmed, dict) else {}
            category_filter = str(confirmed.get("category") or context.get("category", "")).casefold()
            if not category_filter and any(word in query_text for word in ("laptop", "computer", "it hardware", "developer device")):
                category_filter = "it hardware"
            locations = confirmed.get("locations") or context.get("locations", [])
            if isinstance(locations, str):
                locations = [locations]
            region_values = [str(value) for value in locations if value] if isinstance(locations, list) else []
            if not region_values:
                region_values = [region for region in ("Hyderabad", "Bangalore", "Chennai") if region.casefold() in query_text]
            normalize_region = lambda value: "bangalore" if str(value).casefold() == "bengaluru" else str(value).casefold()
            requested_regions = [normalize_region(value) for value in region_values]

            quote_files = self.quote_repository.search(category_filter or None, region_values or None)
            quoted_vendor_ids = {str(quote.get("vendor_id")) for quote in quote_files}

            suppliers = []
            for vendor in self.vendor_master:
                if category_filter and category_filter not in str(vendor["category"]).casefold():
                    continue
                # The quote corpus is the source of eligible suppliers for this
                # local path. An empty quote search must not fall back to every
                # vendor in the synthetic master.
                if str(vendor["vendor_id"]) not in quoted_vendor_ids:
                    continue
                regions = vendor.get("regions", [])
                vendor_regions = {normalize_region(region) for region in regions}
                if requested_regions and not set(requested_regions).issubset(vendor_regions):
                    continue
                transactions = [
                    transaction for transaction in self.vendor_transactions
                    if transaction["vendor_id"] == vendor["vendor_id"]
                    and (not category_filter or category_filter in str(transaction["category"]).casefold())
                ]
                if not transactions:
                    suppliers.append({
                        **vendor,
                        "transaction_count": 0,
                        "historical_spend": None,
                        "historical_currency": None,
                        "average_historical_unit_price": None,
                        "on_time_delivery_rate": None,
                        "average_delivery_days": None,
                        "defect_rate": None,
                        "quote_response_rate": None,
                        "average_quote_response_days": None,
                        "transaction_history": [],
                        "history_status": "no_verified_history",
                    })
                    continue
                total_units = sum(int(row.get("received_units", 0)) for row in transactions)
                total_defects = sum(int(row.get("defective_units", 0)) for row in transactions)
                responses = [row for row in transactions if row.get("responded_to_rfx")]
                response_day_values = [
                    float(row["response_days"])
                    for row in responses
                    if row.get("response_days") is not None
                ]
                delivery_rows = [row for row in transactions if row.get("actual_days") is not None and row.get("promised_days") is not None]
                suppliers.append({
                    **vendor,
                    "transaction_count": len(transactions),
                    "historical_spend": round(sum(float(row["unit_price"]) * int(row["quantity"]) for row in transactions), 2),
                    "historical_currency": transactions[0]["currency"],
                    "average_historical_unit_price": round(sum(float(row["unit_price"]) for row in transactions) / len(transactions), 2),
                    "on_time_delivery_rate": round(sum(row["actual_days"] <= row["promised_days"] for row in delivery_rows) / len(delivery_rows), 4) if delivery_rows else None,
                    "average_delivery_days": round(sum(float(row["actual_days"]) for row in delivery_rows) / len(delivery_rows), 1) if delivery_rows else None,
                    "defect_rate": round(total_defects / total_units, 4) if total_units else None,
                    "quote_response_rate": round(len(responses) / len(transactions), 4),
                    "average_quote_response_days": round(sum(response_day_values) / len(response_day_values), 1) if response_day_values else None,
                    "transaction_history": transactions,
                    "history_status": "synthetic_demo_history",
                })
            evaluation_rubric = confirmed.get("evaluation_rubric", {})
            history_weights = evaluation_rubric.get("history_factor_weights", {}) if isinstance(evaluation_rubric, dict) else {}
            historical_ranking = _rank_supplier_history(suppliers, history_weights if isinstance(history_weights, dict) else {})
            return {
                "source": "synthetic_local_vendor_transaction_history",
                "query": request,
                "requested_regions": requested_regions,
                "supplier_count": len(suppliers),
                "suppliers": suppliers,
                "historical_ranking": historical_ranking,
                "candidate_vendor_ids": sorted(str(supplier["vendor_id"]) for supplier in suppliers),
                "quote_file_count": len(quote_files),
                "quote_file_ids": [str(quote_file["quote_file_id"]) for quote_file in quote_files],
                "quote_files": quote_files,
                "message": "Candidate vendors match the requested category and delivery region. historical_ranking applies the buyer-confirmed supplier-performance weights to the available transaction-history records; this is an invitation prescreen and does not establish current quote or technical compliance.",
            }
        return _traced_tool_call("vendor.history.search", {"request": request, "context": context}, search)

    def extract_quote_file(self, quote_file_id: str) -> dict[str, Any]:
        return _traced_tool_call(
            "quote.file.extract",
            {"quote_file_id": quote_file_id},
            lambda: self.quote_repository.extract_and_store(quote_file_id),
        )

    def simulate_rfp_distribution(self, rfp: dict[str, Any], suppliers: list[Any]) -> dict[str, Any]:
        def distribute() -> dict[str, Any]:
            if not isinstance(rfp, dict):
                raise ValueError("The approved RFP must be a JSON object")
            if not isinstance(suppliers, list) or not suppliers:
                raise ValueError("Provide at least one supplier before distributing the RFP")
            approved = approved_recipients(rfp, suppliers)
            recipients = [
                str(supplier.get("name") or supplier.get("vendor_name") or supplier.get("email") or f"Supplier {index + 1}")
                for index, supplier in enumerate(approved)
            ]
            dispatch_id = str(uuid.uuid4())
            return {
                "dispatch_id": dispatch_id,
                "dispatch_status": "simulated_not_sent",
                "channel": "local_demo",
                "rfp_title": str(rfp.get("title") or "Approved RFP"),
                "supplier_count": len(recipients),
                "recipients": recipients,
                "rfp_digest": rfp_digest(rfp),
                "recipient_results": [
                    {"vendor_id": supplier.get("vendor_id"), "name": name, "email": supplier.get("email"),
                     "status": "simulated_not_sent", "receipt_id": f"{dispatch_id}:{index}"}
                    for index, (supplier, name) in enumerate(zip(approved, recipients))
                ],
                "message": "Demo adapter recorded the distribution request; no email or vendor portal was contacted.",
            }
        return _traced_tool_call("rfp.distribution.simulate", {"rfp": rfp, "suppliers": suppliers}, distribute)

    def extract_quote(self, quote: dict[str, Any]) -> dict[str, Any]:
        def extract() -> dict[str, Any]:
            if not isinstance(quote, dict):
                raise ValueError("Quote input must be a JSON object")
            lead_time = quote.get("lead_time_days", quote.get("delivery_days"))
            if lead_time is None:
                lead_time = quote.get("retry_delivery_days")
            required = ("vendor_name", "unit_price", "currency", "ram_gb", "warranty_years", "freight_usd", "citation")
            missing = [field for field in required if field not in quote]
            if "lead_time_days" not in quote and "delivery_days" not in quote and "retry_delivery_days" not in quote:
                missing.append("lead_time_days")
            if missing:
                raise ValueError(f"Quote is missing required fields: {', '.join(missing)}")
            pack_size = int(quote.get("pack_size", 1))
            if pack_size < 1:
                raise ValueError("Quote pack_size must be a positive integer")
            currency = str(quote["currency"]).upper()
            quoted_price = float(quote["unit_price"])
            unit_price = quoted_price / pack_size
            return {
                "vendor": str(quote["vendor_name"]),
                "vendor_id": str(quote["vendor_id"]) if quote.get("vendor_id") else None,
                "quoted_price": quoted_price,
                "pack_size": pack_size,
                "unit_price": unit_price,
                "currency": currency,
                "warranty_years": int(quote["warranty_years"]) if quote.get("warranty_years") is not None else None,
                "lead_time_days": int(lead_time) if lead_time is not None else None,
                "ram_gb": int(quote["ram_gb"]) if quote.get("ram_gb") is not None else None,
                "ssd_tb": float(quote["ssd_tb"]) if quote.get("ssd_tb") is not None else None,
                "machine_profile": str(quote["machine_profile"]) if quote.get("machine_profile") else None,
                "cpu_model": str(quote["cpu_model"]) if quote.get("cpu_model") else None,
                "operating_system": str(quote["operating_system"]) if quote.get("operating_system") else None,
                "gpu_model": str(quote["gpu_model"]) if quote.get("gpu_model") else None,
                "freight_usd": float(quote["freight_usd"]),
                "sub_supplier": quote.get("sub_supplier"),
                "tax_rate_pct": float(quote["tax_rate_pct"]) if quote.get("tax_rate_pct") is not None else None,
                "tax_included": SampleVendorQuoteRepository._parse_tax_inclusion(quote.get("tax_included")),
                "warranty_extension_cost_per_unit": float(quote["warranty_extension_cost_per_unit"]) if quote.get("warranty_extension_cost_per_unit") is not None else None,
                "warranty_extension_total_years": float(quote["warranty_extension_total_years"]) if quote.get("warranty_extension_total_years") is not None else None,
                "citation": str(quote["citation"]),
                "verbatim_quote": str(quote.get("verbatim_quote", "")),
            }
        return _traced_tool_call("quote.parse", {"quote": quote}, extract)

