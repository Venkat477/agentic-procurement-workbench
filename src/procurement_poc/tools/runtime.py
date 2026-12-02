"""Load and validate shared demo data; compose the domain tool adapters."""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path
from typing import Any

from procurement_poc.storage.quote_repository import SampleVendorQuoteRepository
from procurement_poc.tools.requirements import RequirementsTools
from procurement_poc.tools.suppliers import SupplierTools
from procurement_poc.tools.evaluation import EvaluationTools
from procurement_poc.tools.spend import SpendTools


class DemoTools(RequirementsTools, SupplierTools, EvaluationTools, SpendTools):
    def __init__(self) -> None:
        self.quote_repository = SampleVendorQuoteRepository()
        repo_root = Path(__file__).resolve().parents[3]
        history_path = repo_root / "data" / "sample_vendor_history" / "vendor_history.json"
        history = json.loads(history_path.read_text(encoding="utf-8"))
        vendor_records = history.get("vendors") if isinstance(history, dict) else None
        if not isinstance(vendor_records, list):
            raise ValueError("Vendor history data must contain a vendors array")
        self.vendor_master = tuple({key: value for key, value in record.items() if key != "transactions"} for record in vendor_records)
        self.vendor_transactions = tuple(
            {**transaction, "vendor_id": str(record.get("vendor_id", "")), "category": record.get("category", "")}
            for record in vendor_records
            for transaction in record.get("transactions", [])
            if isinstance(transaction, dict)
        )
        self._validate_vendor_data(vendor_records)
        spend_path = repo_root / "data" / "enterprise_eval" / "spend" / "approved_and_draft_pos_500.csv"
        with spend_path.open(newline="", encoding="utf-8") as handle:
            self.spend_transactions = tuple(dict(row) for row in csv.DictReader(handle))

    def _validate_vendor_data(self, vendor_records: list[dict[str, Any]]) -> None:
        vendors_by_id = {str(vendor.get("vendor_id", "")): vendor for vendor in vendor_records}
        if "" in vendors_by_id or len(vendors_by_id) != len(vendor_records):
            raise ValueError("Vendor history data has a missing or duplicate vendor_id")
        transaction_ids: set[str] = set()
        for transaction in self.vendor_transactions:
            transaction_id = str(transaction.get("transaction_id", ""))
            if not transaction_id or transaction_id in transaction_ids:
                raise ValueError(f"Vendor history data has a missing or duplicate transaction_id: {transaction_id}")
            transaction_ids.add(transaction_id)

        for quote in self.quote_repository.files.values():
            vendor_id = str(quote.get("vendor_id", ""))
            vendor = vendors_by_id.get(vendor_id)
            if not vendor:
                raise ValueError(f"Quote catalog vendor {vendor_id} is missing from vendor history directory")
            accepted_names = {self._identity_key(vendor.get("name", "")), *(self._identity_key(alias) for alias in vendor.get("aliases", []))}
            if self._identity_key(quote.get("vendor_name", "")) not in accepted_names:
                raise ValueError(f"Quote catalog name does not match canonical vendor {vendor_id}")

    @staticmethod
    def _identity_key(value: Any) -> str:
        return re.sub(r"[^a-z0-9]", "", str(value).casefold())

