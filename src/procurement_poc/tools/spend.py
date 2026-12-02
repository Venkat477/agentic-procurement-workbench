"""Spend adapters for the local synthetic procurement corpus."""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Any

from procurement_poc.tools.tracing import _traced_tool_call

def validate_demo_sql(sql: str, tenant_id: str) -> None:
    """Narrow demo guard; production must use SQLGlot AST validation."""
    normalized = " ".join(sql.split()).casefold()
    if ";" in normalized or "select *" in normalized:
        raise ValueError("Only a single explicit-column read query is allowed")
    if not normalized.startswith("select ") or re.search(r"\b(insert|update|delete|drop|alter|create|attach|detach)\b", normalized):
        raise ValueError("Only read-only SELECT queries are allowed")
    if "tenant_id = :tenant_id" not in normalized:
        raise ValueError("Tenant predicate is required")
    if not tenant_id:
        raise ValueError("Authenticated tenant context is required")


class SpendTools:
    def prune_spend_schema(self, question: str) -> list[str]:
        def prune() -> list[str]:
            all_columns = [
                "tenant_id", "invoice_date", "vendor_id", "vendor_name", "category", "subcategory",
                "amount_usd", "currency", "business_unit", "cost_center", "po_id", "contract_id",
            ] + [f"attribute_{index:03d}" for index in range(488)]
            wanted = ["tenant_id", "amount_usd"]
            for column in ("category", "vendor_name", "business_unit", "cost_center", "invoice_date", "currency"):
                if column in question.casefold() and column not in wanted:
                    wanted.append(column)
            return [column for column in wanted if column in all_columns][:15]
        return _traced_tool_call("schema.prune", {"question": question}, prune)

    def safe_spend_query(self, columns: list[str], tenant_id: str) -> str:
        def build_query() -> str:
            allowed = {"tenant_id", "amount_usd", "category", "vendor_name", "business_unit", "cost_center", "invoice_date", "currency"}
            selected = [column for column in columns if column in allowed and column != "tenant_id"]
            if not selected:
                selected = ["amount_usd"]
            dimension = next((col for col in selected if col != "amount_usd"), None)
            if dimension:
                sql = f"SELECT {dimension}, SUM(amount_usd) AS spend_usd FROM spend_fact WHERE tenant_id = :tenant_id GROUP BY {dimension} ORDER BY spend_usd DESC LIMIT 15"
            else:
                sql = "SELECT SUM(amount_usd) AS spend_usd FROM spend_fact WHERE tenant_id = :tenant_id LIMIT 1"
            validate_demo_sql(sql, tenant_id)
            return sql
        return _traced_tool_call("sql.guard", {"columns": columns, "tenant_id": tenant_id}, build_query)

    def execute_spend_demo(self, sql: str) -> list[dict[str, Any]]:
        def execute() -> list[dict[str, Any]]:
            # The demo adapter returns shaped fixture data instead of connecting to a database.
            if "GROUP BY category" in sql:
                return [
                    {"category": "IT Hardware", "spend_usd": 4820000},
                    {"category": "Cloud Services", "spend_usd": 3150000},
                    {"category": "Facilities", "spend_usd": 940000},
                ]
            return [{"spend_usd": 8910000}]
        return _traced_tool_call("spend.read", {"sql": sql}, execute)

    def analyze_historical_spend(
        self,
        question: str,
        tenant_id: str,
        vendor_ids: list[str] | None = None,
        category: str | None = None,
    ) -> dict[str, Any]:
        def analyze() -> dict[str, Any]:
            scoped_tenant = str(tenant_id or "").strip()
            if not scoped_tenant:
                raise ValueError("Spend analysis requires tenant_id from authenticated context")
            vendor_scope_requested = vendor_ids is not None
            requested_vendor_ids = {str(vendor_id).strip() for vendor_id in (vendor_ids or []) if str(vendor_id).strip()}

            canonical_vendors = {str(vendor["vendor_id"]): vendor for vendor in self.vendor_master}
            unknown_vendor_ids = sorted(requested_vendor_ids - set(canonical_vendors))
            scoped_rows = [
                row for row in self.spend_transactions
                if str(row.get("tenant_id", "")) == scoped_tenant
                and str(row.get("status", "")).strip().upper() == "APPROVED"
                and row.get("net_amt_usd") not in (None, "")
                and (not category or str(row.get("category", "")).casefold() == category.casefold())
                and (not vendor_scope_requested or str(row.get("vendor_id", "")) in requested_vendor_ids)
            ]

            if vendor_scope_requested:
                scope_vendor_ids = requested_vendor_ids & set(canonical_vendors)
            else:
                scope_vendor_ids = {
                    vendor_id for vendor_id, vendor in canonical_vendors.items()
                    if not category or str(vendor.get("category", "")).casefold() == category.casefold()
                }
            grouped: dict[str, list[dict[str, Any]]] = {vendor_id: [] for vendor_id in scope_vendor_ids}
            for row in scoped_rows:
                grouped.setdefault(str(row.get("vendor_id", "")), []).append(row)

            def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
                total_spend = Decimal("0")
                total_quantity = 0
                valid_po_count = 0
                prices: list[Decimal] = []
                monthly: dict[str, dict[str, Any]] = {}
                for row in rows:
                    try:
                        spend = Decimal(str(row["net_amt_usd"]))
                        quantity = int(row["quantity"])
                    except (KeyError, InvalidOperation, TypeError, ValueError):
                        continue
                    if quantity <= 0 or spend < 0:
                        continue
                    valid_po_count += 1
                    total_spend += spend
                    total_quantity += quantity
                    prices.append(spend / quantity)
                    month = str(row.get("invoice_date", ""))[:7]
                    if month:
                        bucket = monthly.setdefault(month, {"month": month, "approved_po_count": 0, "approved_quantity": 0, "approved_spend_usd": Decimal("0")})
                        bucket["approved_po_count"] += 1
                        bucket["approved_quantity"] += quantity
                        bucket["approved_spend_usd"] += spend
                monthly_summary = [
                    {
                        **bucket,
                        "approved_spend_usd": round(float(bucket["approved_spend_usd"]), 2),
                        "average_unit_spend_usd": round(float(bucket["approved_spend_usd"] / bucket["approved_quantity"]), 2) if bucket["approved_quantity"] else None,
                    }
                    for _, bucket in sorted(monthly.items())
                ]
                return {
                    "approved_po_count": valid_po_count,
                    "approved_quantity": total_quantity,
                    "approved_spend_usd": round(float(total_spend), 2),
                    "average_unit_spend_usd": round(float(total_spend / total_quantity), 2) if total_quantity else None,
                    "minimum_unit_spend_usd": round(float(min(prices)), 2) if prices else None,
                    "maximum_unit_spend_usd": round(float(max(prices)), 2) if prices else None,
                    "evidence_po_ids": sorted({str(row.get("po_id")) for row in rows if row.get("po_id")})[:5],
                    "monthly_trend": monthly_summary,
                }

            vendor_benchmarks = []
            for vendor_id, rows in sorted(grouped.items()):
                vendor = canonical_vendors.get(vendor_id)
                if not vendor:
                    continue
                vendor_benchmarks.append({
                    "vendor_id": vendor_id,
                    "vendor_name": str(vendor["name"]),
                    "category": str(vendor.get("category", "")),
                    **summarize(rows),
                })
            overall = summarize(scoped_rows)
            return {
                "source": "synthetic_local_transactional_spend",
                "tenant_id": scoped_tenant,
                "category": category,
                "requested_vendor_ids": sorted(requested_vendor_ids),
                "unknown_vendor_ids": unknown_vendor_ids,
                "approved_po_count": overall["approved_po_count"],
                "approved_quantity": overall["approved_quantity"],
                "approved_spend_usd": overall["approved_spend_usd"],
                "average_unit_spend_usd": overall["average_unit_spend_usd"],
                "monthly_trend": overall["monthly_trend"],
                "vendor_benchmarks": vendor_benchmarks,
                "limitations": [
                    "This is synthetic demo spend data, not verified ERP history.",
                    "Only tenant-scoped APPROVED rows with normalized net_amt_usd and positive quantity are included; draft POs are excluded.",
                    "Spend benchmarks do not measure delivery performance, product quality, or quote responsiveness.",
                    "Historical net unit spend may not match current quote tax, warranty, freight, or service terms; use as directional context, not as a scoring adjustment.",
                ],
            }

        return _traced_tool_call(
            "spend.analyze",
            {"question": question, "tenant_id": tenant_id, "vendor_ids": vendor_ids, "category": category},
            analyze,
        )

