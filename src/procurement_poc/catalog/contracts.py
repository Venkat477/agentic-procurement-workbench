"""Schemas and grants advertised by the local Agent Hub."""
from __future__ import annotations

from typing import Any

from procurement_poc.catalog.research import GENERIC_TOOL_CONTRACTS
from procurement_poc.domain.contracts import SUPPLIER_HISTORY_INPUT


QUOTE_RECORD_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["vendor_name", "unit_price", "currency", "ram_gb", "ssd_tb", "lead_time_days", "warranty_years", "freight_usd", "machine_profile", "cpu_model", "operating_system", "gpu_model", "citation"],
    "additionalProperties": False,
    "properties": {
        "vendor_name": {"type": "string"},
        "vendor_id": {"type": ["string", "null"]},
        "unit_price": {"type": "number"},
        "pack_size": {"type": "integer", "minimum": 1},
        "currency": {"type": "string"},
        "ram_gb": {"type": ["integer", "null"]},
        "ssd_tb": {"type": ["number", "null"], "minimum": 0.1},
        "lead_time_days": {"type": ["integer", "null"]},
        "warranty_years": {"type": ["integer", "null"], "minimum": 0},
        "freight_usd": {"type": "number", "minimum": 0, "description": "Enter 0 explicitly if shipping is included or free."},
        "machine_profile": {"type": ["string", "null"], "minLength": 1},
        "cpu_model": {"type": ["string", "null"], "minLength": 1},
        "operating_system": {"type": ["string", "null"], "minLength": 1},
        "gpu_model": {"type": ["string", "null"], "minLength": 1},
        "sub_supplier": {"type": ["string", "null"]},
        "tax_rate_pct": {"type": ["number", "null"], "minimum": 0},
        "tax_included": {"type": ["boolean", "null"]},
        "warranty_extension_cost_per_unit": {"type": ["number", "null"], "minimum": 0},
        "warranty_extension_total_years": {"type": ["number", "null"], "minimum": 0},
        "citation": {"type": "string", "minLength": 1},
        "verbatim_quote": {"type": "string"},
    },
}


EXTRACTED_BID_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["vendor", "quoted_price", "pack_size", "unit_price", "currency", "warranty_years", "warranty_extension_cost_per_unit", "warranty_extension_total_years", "tax_rate_pct", "tax_included", "lead_time_days", "ram_gb", "ssd_tb", "freight_usd", "machine_profile", "cpu_model", "operating_system", "gpu_model", "citation"],
    "additionalProperties": False,
    "properties": {
        "vendor": {"type": "string"},
        "vendor_id": {"type": ["string", "null"]},
        "quoted_price": {"type": "number"},
        "pack_size": {"type": "integer", "minimum": 1},
        "unit_price": {"type": "number"},
        "currency": {"type": "string"},
        "warranty_years": {"type": ["number", "null"], "minimum": 0},
        "lead_time_days": {"type": ["integer", "null"]},
        "ram_gb": {"type": ["integer", "null"]},
        "ssd_tb": {"type": ["number", "null"]},
        "freight_usd": {"type": "number", "minimum": 0},
        "machine_profile": {"type": ["string", "null"]},
        "cpu_model": {"type": ["string", "null"]},
        "operating_system": {"type": ["string", "null"]},
        "gpu_model": {"type": ["string", "null"]},
        "sub_supplier": {"type": ["string", "null"]},
        "tax_rate_pct": {"type": ["number", "null"], "minimum": 0},
        "tax_included": {"type": ["boolean", "null"]},
        "warranty_extension_cost_per_unit": {"type": ["number", "null"], "minimum": 0},
        "warranty_extension_total_years": {"type": ["number", "null"], "minimum": 0},
        "citation": {"type": "string"},
        "verbatim_quote": {"type": "string"},
    },
}


FILE_EXTRACTED_BID_SCHEMA: dict[str, Any] = {
    **EXTRACTED_BID_SCHEMA,
    "required": [*EXTRACTED_BID_SCHEMA["required"], "quote_file_id", "source_file", "record_id", "source_hash", "stored_at", "field_citations", "extraction_status"],
    "properties": {
        **EXTRACTED_BID_SCHEMA["properties"],
        "quoted_price": {"type": ["number", "null"]},
        "pack_size": {"type": ["integer", "null"], "minimum": 1},
        "unit_price": {"type": ["number", "null"]},
        "currency": {"type": ["string", "null"]},
        "freight_usd": {"type": ["number", "null"], "minimum": 0},
        "quote_file_id": {"type": "string"},
        "source_file": {"type": "string"},
        "quote_reference": {"type": ["string", "null"]},
        "record_id": {"type": "string"},
        "source_hash": {"type": "string"},
        "stored_at": {"type": "string"},
        "field_citations": {"type": "object", "additionalProperties": {"type": "string"}},
        "extraction_status": {"type": "string"},
    },
}


LOCAL_TOOL_CONTRACTS: dict[str, dict[str, Any]] = {
    "sop.requirements.extract": {"description": "Read SOP rules and extract evidence-backed requirement candidates.", "input_schema": {"type": "object", "required": ["request", "context"], "additionalProperties": False, "properties": {"request": {"type": "string"}, "context": {"type": "object"}}}, "output_schema": {"type": "object"}, "granted_agent_ids": ["sop_requirements_analyst"], "grant": "read:tenant-sop"},
    "policy.search": {"description": "Search approved procurement policy snippets.", "input_schema": {"type": "object", "required": ["query"], "additionalProperties": False, "properties": {"query": {"type": "string"}}}, "output_schema": {"type": "array", "items": {"type": "string"}}, "granted_agent_ids": ["rfp_policy_architect", "compliance_tco_evaluator"], "grant": "read:tenant-policy"},
    "msa.lookup": {"description": "Look up an active agreement for a procurement category.", "input_schema": {"type": "object", "required": ["category"], "additionalProperties": False, "properties": {"category": {"type": "string"}}}, "output_schema": {"type": "object"}, "granted_agent_ids": ["rfp_policy_architect", "compliance_tco_evaluator"], "grant": "read:tenant-agreements"},
    "vendor.history.search": {"description": "Read tenant-scoped vendor history and search the approved local sample quote-file catalog by category and delivery region.", "input_schema": {"type": "object", "required": ["request", "context"], "additionalProperties": False, "properties": {"request": {"type": "string"}, "context": {"type": "object"}}}, "output_schema": {"type": "object"}, "granted_agent_ids": ["vendor_discovery_history_analyst"], "grant": "read:tenant-vendor-history"},
    "rfp.distribution.simulate": {"description": "Record a local simulated RFP distribution; no external message is sent.", "input_schema": {"type": "object", "required": ["rfp", "suppliers"], "additionalProperties": False, "properties": {"rfp": {"type": "object"}, "suppliers": {"type": "array", "minItems": 1, "items": {"type": "object", "required": ["vendor_id", "email"], "properties": {"vendor_id": {"type": "string", "minLength": 1}, "email": {"type": "string", "minLength": 1}}}}}}, "output_schema": {"type": "object"}, "granted_agent_ids": ["supplier_outreach_coordinator"], "grant": "local-demo-only"},
    "quote.parse": {"description": "Parse and normalize one buyer-submitted quote record while preserving absent technical specifications as null for review.", "input_schema": {"type": "object", "required": ["quote"], "additionalProperties": False, "properties": {"quote": QUOTE_RECORD_SCHEMA}}, "output_schema": EXTRACTED_BID_SCHEMA, "granted_agent_ids": ["vendor_bid_extractor"], "grant": "read:buyer-submitted-quote"},
    "quote.file.extract": {"description": "Read one allowlisted sample vendor quote file, normalize variant keys and units, preserve evidence references and gaps, and store the normalized record in SQLite.", "input_schema": {"type": "object", "required": ["quote_file_id"], "additionalProperties": False, "properties": {"quote_file_id": {"type": "string"}}}, "output_schema": FILE_EXTRACTED_BID_SCHEMA, "granted_agent_ids": ["vendor_quote_file_extractor"], "grant": "read:sample-quote-file,write:normalized-quote-record"},
    "tco.score": {"description": "Deterministic compliance and weighted TCO scoring using confirmed inputs.", "input_schema": {"type": "object", "required": ["bids", "confirmed_requirements", "supplier_history", "shortlist_size"], "additionalProperties": False, "properties": {"bids": {"type": "array", "minItems": 1}, "confirmed_requirements": {"type": "object"}, "supplier_history": SUPPLIER_HISTORY_INPUT, "shortlist_size": {"type": ["integer", "null"], "minimum": 1}}}, "output_schema": {"type": "object"}, "granted_agent_ids": ["compliance_tco_evaluator"], "grant": "execute:deterministic-score"},
    "supplier_graph.query": {"description": "Read supplier relationship and sub-supplier risk edges.", "input_schema": {"type": "object", "required": ["supplier_names"], "additionalProperties": False, "properties": {"supplier_names": {"type": "array", "items": {"type": "string"}}}}, "output_schema": {"type": "array", "items": {"type": "object"}}, "granted_agent_ids": ["compliance_tco_evaluator"], "grant": "read:tenant-supplier-graph"},
    "schema.prune": {"description": "Narrow a wide spend schema to approved candidate columns.", "input_schema": {"type": "object", "required": ["question"], "additionalProperties": False, "properties": {"question": {"type": "string"}}}, "output_schema": {"type": "array", "items": {"type": "string"}}, "granted_agent_ids": ["spend_nl2sql_analyst"], "grant": "read:tenant-spend-schema"},
    "sql.guard": {"description": "Validate a read-only, tenant-scoped spend query plan.", "input_schema": {"type": "object", "required": ["columns", "tenant_id"], "additionalProperties": False, "properties": {"columns": {"type": "array", "items": {"type": "string"}}, "tenant_id": {"type": "string"}}}, "output_schema": {"type": "string"}, "granted_agent_ids": ["spend_nl2sql_analyst"], "grant": "read:tenant-spend"},
    "spend.read": {"description": "Execute the local demo's shaped spend query.", "input_schema": {"type": "object", "required": ["sql"], "additionalProperties": False, "properties": {"sql": {"type": "string"}}}, "output_schema": {"type": "array", "items": {"type": "object"}}, "granted_agent_ids": ["spend_nl2sql_analyst"], "grant": "read:tenant-spend"},
    "spend.analyze": {"description": "Aggregate tenant-scoped approved procurement spend by canonical vendor and month, including unit-price benchmarks from approved quantity and net USD spend.", "input_schema": {"type": "object", "required": ["question", "tenant_id"], "additionalProperties": False, "properties": {"question": {"type": "string"}, "tenant_id": {"type": "string", "minLength": 1}, "category": {"type": ["string", "null"]}, "vendor_ids": {"type": ["array", "null"], "items": {"type": "string"}}}}, "output_schema": {"type": "object", "properties": {"tenant_id": {"type": "string"}, "approved_po_count": {"type": "integer"}, "approved_quantity": {"type": "integer"}, "approved_spend_usd": {"type": "number"}, "average_unit_spend_usd": {"type": ["number", "null"]}, "monthly_trend": {"type": "array"}, "vendor_benchmarks": {"type": "array"}, "limitations": {"type": "array", "items": {"type": "string"}}}}, "granted_agent_ids": ["procurement_spend_analyst"], "grant": "read:tenant-spend"},
}


LOCAL_TOOL_CONTRACTS.update(GENERIC_TOOL_CONTRACTS)


LOCAL_TOOL_CONTRACTS['rfp.distribution.simulate']['granted_agent_ids'].append('procurement_rfp_distribution')

