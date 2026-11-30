"""Validate canonical vendor identity across seeded quote, history, and spend data."""

from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]


def identity_key(value: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value).casefold())


def fail(message: str) -> None:
    raise SystemExit(f"Vendor data validation failed: {message}")


def main() -> None:
    history = json.loads((ROOT / "data/sample_vendor_history/vendor_history.json").read_text(encoding="utf-8"))
    vendors = history.get("vendors")
    if not isinstance(vendors, list):
        fail("vendor_history.json must contain a vendors array")
    vendors_by_id = {str(vendor.get("vendor_id", "")): vendor for vendor in vendors}
    if "" in vendors_by_id or len(vendors_by_id) != len(vendors):
        fail("vendor directory contains a missing or duplicate vendor_id")

    transaction_ids: set[str] = set()
    transaction_count = 0
    vendors_with_history = set()
    for vendor in vendors:
        vendor_id = str(vendor["vendor_id"])
        for transaction in vendor.get("transactions", []):
            transaction_id = str(transaction.get("transaction_id", ""))
            if not transaction_id or transaction_id in transaction_ids:
                fail(f"missing or duplicate transaction_id {transaction_id!r}")
            transaction_ids.add(transaction_id)
            transaction_count += 1
            vendors_with_history.add(vendor_id)

    manifest = json.loads((ROOT / "data/sample_vendor_quotes/manifest.json").read_text(encoding="utf-8"))
    quote_records = manifest.get("quotes", [])
    for quote in quote_records:
        vendor_id = str(quote.get("vendor_id", ""))
        vendor = vendors_by_id.get(vendor_id)
        if not vendor:
            fail(f"quote {quote.get('quote_file_id')} references unknown vendor {vendor_id}")
        accepted_names = {identity_key(vendor["name"]), *(identity_key(alias) for alias in vendor.get("aliases", []))}
        if identity_key(quote.get("vendor_name", "")) not in accepted_names:
            fail(f"quote {quote.get('quote_file_id')} name does not match canonical ID {vendor_id}")
        if quote.get("category") != vendor.get("category"):
            fail(f"quote {quote.get('quote_file_id')} category does not match vendor {vendor_id}")
        vendor_regions = {identity_key(region) for region in vendor.get("regions", [])}
        if not {identity_key(region) for region in quote.get("regions", [])}.issubset(vendor_regions):
            fail(f"quote {quote.get('quote_file_id')} regions exceed vendor {vendor_id}'s directory regions")

    spend_path = ROOT / "data/enterprise_eval/spend/approved_and_draft_pos_500.csv"
    with spend_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        required_columns = {"tenant_id", "vendor_id", "vendor_name", "category", "status", "quantity", "net_amt_usd", "draft_po_amt", "po_id"}
        if not required_columns.issubset(set(reader.fieldnames or [])):
            fail("spend CSV is missing fields required for vendor benchmarking")
        rows = list(reader)
    if len(rows) != 500:
        fail(f"spend fixture has {len(rows)} rows; expected 500")
    for row in rows:
        vendor_id = str(row.get("vendor_id", ""))
        vendor = vendors_by_id.get(vendor_id)
        if not vendor:
            fail(f"spend row {row.get('po_id')} references unknown vendor {vendor_id}")
        accepted_names = {identity_key(vendor["name"]), *(identity_key(alias) for alias in vendor.get("aliases", []))}
        if identity_key(row.get("vendor_name", "")) not in accepted_names:
            fail(f"spend row {row.get('po_id')} name does not match canonical ID {vendor_id}")
        if int(row.get("quantity", "0")) <= 0:
            fail(f"spend row {row.get('po_id')} has non-positive quantity")
        status = str(row.get("status", "")).upper()
        if status == "APPROVED" and not row.get("net_amt_usd"):
            fail(f"approved spend row {row.get('po_id')} is missing net_amt_usd")
        if status == "DRAFT" and not row.get("draft_po_amt"):
            fail(f"draft spend row {row.get('po_id')} is missing draft_po_amt")

    wide_schema = json.loads((ROOT / "data/enterprise_eval/spend/schema_500_columns.json").read_text(encoding="utf-8"))
    if len(wide_schema.get("columns", [])) != wide_schema.get("column_count") or wide_schema.get("column_count") != 500:
        fail("wide spend schema must describe exactly 500 columns")
    if "quantity" not in {column.get("name") for column in wide_schema["columns"]}:
        fail("wide spend schema must include quantity for historical unit-spend analysis")

    security = json.loads((ROOT / "data/enterprise_eval/security/tc13_tenants_and_injection.json").read_text(encoding="utf-8"))
    for group in ("permitted_rows", "forbidden_rows"):
        for row in security.get(group, []):
            vendor = vendors_by_id.get(str(row.get("vendor_id", "")))
            if not vendor or identity_key(row.get("vendor_name", "")) != identity_key(vendor["name"]):
                fail(f"security fixture {group} contains an unknown or mismatched vendor identity")

    no_history = sorted(set(vendors_by_id) - vendors_with_history)
    print(
        f"Vendor data valid: {len(vendors_by_id)} canonical vendors, "
        f"{len(quote_records)} quote records, {transaction_count} history transactions, "
        f"{len(rows)} spend rows."
    )
    if no_history:
        print("Vendors without verified transaction history (will remain unscored): " + ", ".join(no_history))


if __name__ == "__main__":
    main()
