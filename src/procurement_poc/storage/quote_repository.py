from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from procurement_poc.storage.sqlite_utils import sqlite_connection


class SampleVendorQuoteRepository:
    """Local heterogeneous quote corpus and persistent normalized-record store."""

    FX_TO_USD = {"USD": 1.0, "EUR": 1.08, "INR": 0.012, "GBP": 1.27}
    CURRENCY_ALIASES = {"₹": "INR", "$": "USD", "€": "EUR", "£": "GBP"}
    FIELD_ALIASES = {
        "vendor": {"vendor", "vendorname", "supplier", "suppliername", "name"},
        "vendor_id": {"vendorid", "vendorcode", "vendorno", "supplierid", "suppliercode"},
        "quote_reference": {"quoteref", "quotereference", "quoteid", "proposalref", "reference"},
        "price": {"price", "baseprice", "quotedprice", "quotevalue", "offerprice", "unitprice", "unitrate", "rate", "unitcost"},
        "currency": {"currency", "currencycode"},
        "pack_size": {"packsize", "packbasis", "quantityperpack", "unitsperpack"},
        "ram": {"ram", "ramgb", "memory", "memorysize"},
        "ssd": {"ssd", "ssdtb", "storage", "drive", "disk", "storagecapacity"},
        "delivery": {"delivery", "deliverydays", "deliverycommitment", "deliveryeta", "leadtime", "leadtimedays", "shipsla", "promisedays"},
        "warranty": {"warranty", "warrantyterm", "warrantyyears", "manufacturerwarranty"},
        "warranty_extension_cost": {"warrantyextensioncost", "warrantyextensioncostperunit", "warrantyupgradecost", "extendedwarrantycost"},
        "warranty_extension_total_years": {"warrantyextensiontotalyears", "warrantyupgradetotalyears", "extendedwarrantyterm", "upgradeprovidesyears"},
        "tax_rate": {"taxrate", "taxratepct", "gstrate", "gst", "gstpercent", "gstpct"},
        "tax_included": {"taxincluded", "gstincluded", "taxbasis", "taxtreatment", "pricebasis"},
        "freight": {"freight", "shipping", "shippingcost", "deliverycharge"},
        "machine_profile": {"tier", "devicetier", "machineprofile", "profile", "productgroup", "formfactor", "model"},
        "cpu": {"cpu", "processor", "processormodel", "processorclass"},
        "operating_system": {"os", "operatingsystem"},
        "gpu": {"gpu", "graphics", "graphicscard", "gpumodel"},
        "sub_supplier": {"subsupplier", "subsuppliername", "subsupplierid", "subsidiary", "oem", "manufacturer"},
    }

    def __init__(self, corpus_path: str | Path | None = None, database_path: str | Path | None = None) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        self.corpus_path = Path(corpus_path or repo_root / "data" / "sample_vendor_quotes").resolve()
        configured_db = database_path or os.environ.get("PROCUREMENT_QUOTE_DB") or repo_root / ".data" / "normalized_vendor_quotes.sqlite3"
        self.database_path = Path(configured_db).resolve()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path = self.corpus_path / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        records = manifest.get("quotes") if isinstance(manifest, dict) else None
        if not isinstance(records, list):
            raise ValueError("Sample quote manifest must contain a quotes array")
        self.files = {str(record["quote_file_id"]): record for record in records if isinstance(record, dict) and record.get("quote_file_id")}
        self._initialize_store()

    def search(self, category: str | None, locations: list[str] | None) -> list[dict[str, Any]]:
        category_key = self._key(category or "")
        requested_regions = {self._region_key(value) for value in (locations or []) if value}
        found = []
        for record in self.files.values():
            if category_key and category_key not in self._key(str(record.get("category", ""))):
                continue
            regions = {self._region_key(value) for value in record.get("regions", [])}
            if requested_regions and not requested_regions.issubset(regions):
                continue
            found.append({key: record[key] for key in ("quote_file_id", "vendor_id", "vendor_name", "category", "regions", "file_name", "format") if key in record})
        return found

    def extract_and_store(self, quote_file_id: str) -> dict[str, Any]:
        record = self.files.get(str(quote_file_id))
        if not record:
            raise LookupError(f"Quote file is not in the approved sample corpus: {quote_file_id}")
        source_path = (self.corpus_path / str(record["file_name"])).resolve()
        if not source_path.is_relative_to(self.corpus_path) or not source_path.is_file():
            raise ValueError(f"Quote file is missing or outside the sample corpus: {record.get('file_name')}")
        content = source_path.read_text(encoding="utf-8")
        source_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
        entries = self._read_entries(source_path, content, str(record.get("format", "")))
        normalized = self._normalize(entries, record, source_path.name, content, source_hash)
        record_id = f"{quote_file_id}:{source_hash[:16]}"
        normalized["record_id"] = record_id
        normalized["source_hash"] = source_hash
        normalized["stored_at"] = datetime.now(timezone.utc).isoformat()
        with sqlite_connection(self.database_path, timeout=30) as connection:
            connection.execute("PRAGMA busy_timeout = 30000")
            connection.execute(
                """INSERT INTO normalized_vendor_quotes
                   (record_id, quote_file_id, vendor_id, vendor_name, source_file, source_hash, normalized_json, stored_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(record_id) DO UPDATE SET normalized_json=excluded.normalized_json, stored_at=excluded.stored_at""",
                (
                    record_id,
                    quote_file_id,
                    normalized.get("vendor_id"),
                    normalized.get("vendor"),
                    source_path.name,
                    source_hash,
                    json.dumps(normalized, ensure_ascii=False, sort_keys=True),
                    normalized["stored_at"],
                ),
            )
        return normalized

    def _initialize_store(self) -> None:
        with sqlite_connection(self.database_path, timeout=30) as connection:
            connection.execute("PRAGMA busy_timeout = 30000")
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute(
                """CREATE TABLE IF NOT EXISTS normalized_vendor_quotes (
                    record_id TEXT PRIMARY KEY,
                    quote_file_id TEXT NOT NULL,
                    vendor_id TEXT,
                    vendor_name TEXT,
                    source_file TEXT NOT NULL,
                    source_hash TEXT NOT NULL,
                    normalized_json TEXT NOT NULL,
                    stored_at TEXT NOT NULL
                )"""
            )
            connection.execute("CREATE INDEX IF NOT EXISTS idx_normalized_quotes_vendor ON normalized_vendor_quotes(vendor_id, stored_at DESC)")

    def _read_entries(self, path: Path, content: str, file_format: str) -> list[tuple[str, Any, str]]:
        entries: list[tuple[str, Any, str]] = []
        if file_format == "json" or path.suffix.casefold() == ".json":
            payload = json.loads(content)
            self._flatten_json(payload, "", path.name, entries)
        elif file_format == "csv" or path.suffix.casefold() == ".csv":
            reader = csv.DictReader(content.splitlines())
            row = next(reader, None)
            if row:
                row_number = 2
                for key, value in row.items():
                    if key and value is not None and str(value).strip():
                        entries.append((str(key), value.strip(), f"{path.name}#row={row_number}&column={key}"))
        else:
            for line_number, line in enumerate(content.splitlines(), start=1):
                if ":" in line:
                    key, value = line.split(":", 1)
                elif "=" in line:
                    key, value = line.split("=", 1)
                else:
                    continue
                if key.strip() and value.strip():
                    entries.append((key.strip(), value.strip(), f"{path.name}#line={line_number}"))
        return entries

    def _flatten_json(self, value: Any, prefix: str, source_file: str, entries: list[tuple[str, Any, str]]) -> None:
        if isinstance(value, dict):
            for key, child in value.items():
                path = f"{prefix}.{key}" if prefix else str(key)
                self._flatten_json(child, path, source_file, entries)
        elif isinstance(value, list):
            for index, child in enumerate(value):
                self._flatten_json(child, f"{prefix}[{index}]", source_file, entries)
        else:
            entries.append((prefix, value, f"{source_file}#/{prefix.replace('.', '/') }"))

    def _normalize(
        self,
        entries: list[tuple[str, Any, str]],
        metadata: dict[str, Any],
        source_file: str,
        verbatim: str,
        source_hash: str,
    ) -> dict[str, Any]:
        def find(name: str) -> tuple[Any, str | None, str | None]:
            aliases = self.FIELD_ALIASES[name]
            for key, value, citation in entries:
                normalized_key = self._key(key.rsplit(".", 1)[-1])
                if normalized_key in aliases and value is not None and str(value).strip():
                    return value, key, citation
            return None, None, None

        values: dict[str, Any] = {}
        source_keys: dict[str, str] = {}
        citations: dict[str, str] = {}
        for canonical in self.FIELD_ALIASES:
            value, key, citation = find(canonical)
            values[canonical] = value
            if key:
                source_keys[canonical] = key.rsplit(".", 1)[-1]
            if citation:
                citations[canonical] = citation

        vendor = self._clean_text(values["vendor"]) or str(metadata.get("vendor_name") or "Unknown supplier")
        vendor_id = self._clean_text(values["vendor_id"]) or metadata.get("vendor_id")
        quote_reference = self._clean_text(values["quote_reference"])
        price_value, _ = self._parse_money(values["price"])
        currency = self._currency(values["currency"], values["price"])
        pack_size = self._parse_pack_size(values["pack_size"], values["price"])
        if pack_size is None and values["pack_size"] is None and self._looks_like_unit_rate(source_keys.get("price"), values["price"]):
            pack_size = 1
        unit_price = float(Decimal(str(price_value)) / Decimal(str(pack_size))) if price_value is not None and pack_size else None
        freight_value, _ = self._parse_money(values["freight"])
        freight_currency = self._currency(None, values["freight"]) or currency
        freight_usd = None
        if values["freight"] is not None:
            if self._is_included_or_free(values["freight"]):
                freight_usd = 0.0
            elif freight_value is not None and freight_currency in self.FX_TO_USD:
                freight_usd = round(float(Decimal(str(freight_value)) * Decimal(str(self.FX_TO_USD[freight_currency]))), 2)

        field_values = {
            "ram_gb": self._parse_capacity(values["ram"], "GB", entries, "ram"),
            "ssd_tb": self._parse_capacity(values["ssd"], "TB", entries, "ssd"),
            "lead_time_days": self._parse_duration(values["delivery"], entries, "delivery"),
            "warranty_years": self._parse_duration(values["warranty"], entries, "warranty"),
            "warranty_extension_total_years": self._parse_duration(values["warranty_extension_total_years"], entries, "warranty_extension_total_years"),
            "tax_rate_pct": self._parse_percentage(values["tax_rate"]),
            "tax_included": self._parse_tax_inclusion(values["tax_included"]),
        }
        extension_cost, _ = self._parse_money(values["warranty_extension_cost"])
        summary_citation = f"{source_file}#{quote_reference}" if quote_reference else f"{source_file}#quote"
        return {
            "quote_file_id": metadata["quote_file_id"],
            "source_file": source_file,
            "vendor": vendor,
            "vendor_id": vendor_id,
            "quote_reference": quote_reference,
            "quoted_price": price_value,
            "pack_size": pack_size,
            "unit_price": unit_price,
            "currency": currency,
            **field_values,
            "warranty_extension_cost_per_unit": extension_cost,
            "freight_usd": freight_usd,
            "machine_profile": self._usable_text(values["machine_profile"]),
            "cpu_model": self._usable_text(values["cpu"]),
            "operating_system": self._usable_text(values["operating_system"]),
            "gpu_model": self._usable_text(values["gpu"]),
            "sub_supplier": self._usable_text(values["sub_supplier"]),
            "citation": summary_citation,
            "field_citations": citations,
            "verbatim_quote": verbatim,
            "extraction_status": "normalized_with_gaps" if any(value is None for value in (
                price_value, currency, pack_size, unit_price, field_values["tax_included"], freight_usd,
                field_values["ram_gb"], field_values["ssd_tb"], field_values["lead_time_days"], field_values["warranty_years"],
                *( [field_values["tax_rate_pct"]] if field_values["tax_included"] is False else [] ),
                self._usable_text(values["machine_profile"]), self._usable_text(values["cpu"]),
                self._usable_text(values["operating_system"]), self._usable_text(values["gpu"]),
            )) else "normalized",
            "source_hash": source_hash,
        }

    @staticmethod
    def _key(value: str) -> str:
        return re.sub(r"[^a-z0-9]", "", str(value).casefold())

    @staticmethod
    def _region_key(value: Any) -> str:
        key = re.sub(r"[^a-z]", "", str(value).casefold())
        return "bangalore" if key == "bengaluru" else key

    @staticmethod
    def _clean_text(value: Any) -> str | None:
        if value is None or isinstance(value, (dict, list)):
            return None
        text = str(value).strip()
        return text or None

    @classmethod
    def _usable_text(cls, value: Any) -> str | None:
        text = cls._clean_text(value)
        if not text or text.casefold() in {"not stated", "n/a", "na", "none", "unknown", "-"}:
            return None
        return text

    @staticmethod
    def _currency(currency_value: Any, quote_value: Any) -> str | None:
        value = f"{currency_value or ''} {quote_value or ''}".upper()
        for code in ("INR", "USD", "EUR", "GBP"):
            if code in value:
                return code
        for symbol, code in SampleVendorQuoteRepository.CURRENCY_ALIASES.items():
            if symbol in value:
                return code
        return None

    @staticmethod
    def _parse_percentage(value: Any) -> float | None:
        if value is None:
            return None
        match = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*%?", str(value))
        if not match:
            return None
        try:
            return float(Decimal(match.group(1)))
        except InvalidOperation:
            return None

    @staticmethod
    def _parse_tax_inclusion(value: Any) -> bool | None:
        if isinstance(value, bool):
            return value
        text = str(value or "").casefold()
        if any(token in text for token in ("exclusive", "excluded", "excl", "extra", "additional", "plus tax", "before tax", "added separately", "added on top")):
            return False
        if any(token in text for token in ("inclusive", "included", "incl", "including", "no tax", "tax exempt")):
            return True
        return None

    @staticmethod
    def _parse_money(value: Any) -> tuple[float | None, str | None]:
        if value is None:
            return None, None
        text = str(value).strip().casefold()
        if re.search(r"-\s*\d", text):
            return None, None
        match = re.search(r"(?<![a-z])([0-9][0-9,]*(?:\.[0-9]+)?)\s*(k|thousand|lakh|lac|cr|crore)?\b", text)
        if not match:
            return None, None
        number = match.group(1).replace(",", "")
        multiplier = {"k": 1000, "thousand": 1000, "lakh": 100000, "lac": 100000, "cr": 10000000, "crore": 10000000}.get(match.group(2) or "", 1)
        try:
            amount = Decimal(number) * Decimal(multiplier)
        except InvalidOperation:
            return None, None
        return float(amount), text

    @staticmethod
    def _parse_pack_size(explicit_value: Any, price_text: Any) -> int | None:
        if explicit_value is not None:
            text = str(explicit_value)
            if re.search(r"-\s*\d|\d\s*(?:–|to)\s*\d|\d\.\d", text):
                return None
            match = re.search(r"\b(\d+)\b", text)
            size = int(match.group(1)) if match else 0
            return size if size > 0 else None
        price = str(price_text or "")
        match = re.search(r"(?:per|for|/)\s*(\d+)\s*[- ]?(?:pack|units?|devices?|laptops?|pcs?)\b", price, re.I)
        return int(match.group(1)) if match else None

    @staticmethod
    def _looks_like_unit_rate(price_key: str | None, price_text: Any) -> bool:
        key = SampleVendorQuoteRepository._key(price_key or "")
        text = str(price_text or "").casefold()
        return key in {"unitprice", "unitrate", "unitcost", "priceperunit"} or bool(re.search(r"\b(each|per\s+(?:unit|device|laptop)|/\s*unit)\b", text))

    @staticmethod
    def _is_included_or_free(value: Any) -> bool:
        text = str(value).casefold()
        if re.search(r"\b(?:not|excl(?:uded|usive)?|extra|additional)\b", text):
            return False
        return any(token in text for token in ("included", "free", "no charge", "at no cost")) or text.strip() in {"0", "0.00"}

    @classmethod
    def _parse_capacity(cls, value: Any, target_unit: str, entries: list[tuple[str, Any, str]], semantic: str) -> int | float | None:
        if value is None or cls._usable_text(value) is None:
            return None
        key = next((label for label, candidate, _ in entries if candidate == value and cls._key(label.rsplit(".", 1)[-1]) in cls.FIELD_ALIASES[semantic]), "")
        text = str(value).strip()
        match = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*(GB|TB|MB)?", text, re.I)
        if not match:
            return None
        try:
            number = Decimal(match.group(1))
        except InvalidOperation:
            return None
        unit = (match.group(2) or "").upper()
        normalized_key = cls._key(key.rsplit(".", 1)[-1])
        if semantic == "ram":
            if unit == "TB":
                number *= 1000
            elif unit == "MB":
                number /= 1024
            elif not unit and normalized_key not in {"ramgb"}:
                return None
            return int(number) if number == number.to_integral_value() else float(number)
        if unit == "TB" or (not unit and normalized_key == "ssdtb"):
            pass
        elif unit == "GB" or (not unit and normalized_key == "ssdgb"):
            number /= 1000
        elif unit == "MB":
            number /= 1_000_000
        elif not unit:
            return None
        return float(number)

    @classmethod
    def _parse_duration(cls, value: Any, entries: list[tuple[str, Any, str]], semantic: str) -> int | float | None:
        if value is None or cls._usable_text(value) is None:
            return None
        key = next((label for label, candidate, _ in entries if candidate == value and cls._key(label.rsplit(".", 1)[-1]) in cls.FIELD_ALIASES[semantic]), "")
        text = str(value).strip().casefold()
        # A range or an unsupported unit is not a precise commitment. Do not
        # take its first number and accidentally turn it into policy compliance.
        if re.search(r"\d\s*(?:-|–|to)\s*\d|-\s*\d", text):
            return None
        number_words = {
            "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
            "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
        }
        match = re.search(r"([0-9]+(?:\.[0-9]+)?|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\s*(business\s+days?|calendar\s+days?|days?|weeks?|months?|years?|yrs?|yr)?", text)
        if not match:
            return None
        try:
            amount = number_words.get(match.group(1), match.group(1))
            number = Decimal(str(amount))
        except InvalidOperation:
            return None
        unit = re.sub(r"\s+", " ", match.group(2) or "").strip()
        normalized_key = cls._key(key.rsplit(".", 1)[-1])
        if semantic == "delivery":
            if unit and not any(token in unit for token in ("day", "week")):
                return None
            if "week" in unit:
                number *= 7
            elif "business day" in unit:
                number *= Decimal(7) / Decimal(5)
            elif not unit and "day" not in normalized_key:
                return None
            return int(math.ceil(number))
        if unit and not any(token in unit for token in ("month", "year", "yr")):
            return None
        if "month" in unit:
            number /= 12
        elif not unit and not any(token in normalized_key for token in ("year", "yr")):
            return None
        return int(number) if number == number.to_integral_value() else float(number)
