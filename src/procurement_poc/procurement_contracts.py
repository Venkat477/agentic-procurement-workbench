"""Shared data contracts for the local procurement adapters."""

# Supported scope of a fixed sample corpus, not a category router.
LAPTOP_FIXTURE_SCOPE = {
    'match_any': [r'\b(?:laptops?|notebooks?|computers?)\b'],
    'description': 'The local SOP, quote intake/extraction, scoring, shortlist, RFP and distribution adapters cover laptop/computer procurement only; the current request must explicitly identify that scope.',
    'alternative': 'Use the category-independent procurement requirements, supplier research, RFP author and approved distribution capabilities for other or unspecified categories.',
}

SOURCING_COMPLETION = {
    "id": "procurement_rfp_distribution_v1",
    "match_any": [
        r"\b(?:request|obtain|collect)\s+(?:supplier\s+)?(?:quotes?|quotations?|proposals?)\b",
        r"(?:^\s*|[.;]\s*|\b(?:please|to|and|then)\s+|\b(?:can|could|will|would)\s+you\s+)(?:source|procure|buy|purchase)\b",
        r"(?:^\s*|\b(?:start|begin|run|complete|help with)\s+(?:(?:a|the|new|full|end-to-end)\s+)*)sourcing\b",
        r"\b(?:start|begin|run|complete)\s+(?:(?:a|the|new|full|end-to-end)\s+)*procurement\b",
        r"\b(?:send|distribute|dispatch|issue)\b[^.;]*\b(?:rfp|rfq|rfx|invitations?)\b",
        r"\b(?:rfp|rfq|rfx)\b[^.;]*\b(?:send|distribute|dispatch)\b",
    ],
    "exclude_any": [
        r"\b(?:shortlist|comparison|evaluation|draft|research|requirements|rfp preparation)\s+only\b",
        r"\b(?:only|just)\s+(?:shortlist|compare|evaluate|draft|prepare)\b(?![\s\S]*\b(?:send|distribute|dispatch|issue)\b)",
        r"\b(?:do not|don't|without|no)\s+(?:send(?:ing)?|distribut(?:e|ing|ion)|dispatch(?:ing)?|outreach|supplier contact)\b(?![^.;]*\b(?:until|before|without approval)\b)",
    ],
    "agent_id": "supplier_outreach_coordinator",
    "agent_ids": ["supplier_outreach_coordinator", "procurement_rfp_distribution"],
    "result_field": "distribution_complete",
    "criterion": "The buyer reviews and approves the final RFP, and distribution is confirmed for every recipient on that approved RFP. Local simulated dispatch must be explicitly labeled; shortlist approval alone does not complete this sourcing workflow.",
}

SUPPLIER_HISTORY_ITEM = {
    "type": "object",
    "required": ["vendor_id", "name", "transaction_count", "on_time_delivery_rate", "defect_rate", "quote_response_rate"],
    "properties": {
        "vendor_id": {"type": "string"},
        "name": {"type": "string"},
        "transaction_count": {"type": "integer", "minimum": 0},
        **{key: {"type": ["number", "null"], "minimum": 0, "maximum": 1}
           for key in ("on_time_delivery_rate", "defect_rate", "quote_response_rate")},
    },
}
SUPPLIER_HISTORY_INPUT = {
    "type": "array", "minItems": 1, "items": SUPPLIER_HISTORY_ITEM,
    "description": "Detailed supplier performance records from the discovery result's suppliers array. Do not bind historical_ranking: that summary lacks the measured rates needed for scoring. Unknown rates must be explicit null values.",
}
CPU_REQUIREMENT_SCHEMA = {
    "type": "string", "minLength": 1,
    "pattern": r"^(?!\s*[+-]?\d+(?:\.\d+)?\s*$).*\S.*$",
    "title": "CPU requirement",
    "description": "Enter a minimum core count with units (for example, 8 cores), a processor model, or supplier to propose. A bare number is ambiguous.",
    "x-validation-message": "Specify the CPU requirement with units, such as 8 cores, or a processor model. A bare number is ambiguous.",
}

SHORTLIST_DECISION_SCHEMA = {
    "type": "object",
    "required": ["stage", "scope", "counts", "offers", "exclusions", "count_note"],
    "properties": {
        "stage": {"type": "string", "enum": ["supplier_shortlist"]},
        "scope": {"type": "string"}, "counts": {"type": "object"},
        "ram_summary": {"type": ["object", "null"]},
        "offers": {"type": "array", "items": {"type": "object"}},
        "exclusions": {"type": "array", "items": {"type": "object"}},
        "count_note": {"type": "string"},
    },
}
